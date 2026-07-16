import json
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import (
    CheckTask, CheckResult, AnalysisResult, GEOReport, ScoreHistory,
    Brand, QuestionGroup, Question, AIEngine,
)
from app.services.providers.volcengine import VolcEngineProvider
from app.services.analyzer import analyze_rules
from app.services.llm_analyzer import llm_analyze
from app.services.scorer import calc_geo_score, aggregate_scores


class TaskExecutor:
    """检测任务执行器"""

    def __init__(self, db: AsyncSession, provider: VolcEngineProvider):
        self.db = db
        self.provider = provider

    async def execute(self, task_id: int) -> CheckTask:
        """
        执行检测任务的主流程：
        1. 加载任务和关联数据
        2. 更新任务状态为 running
        3. 遍历问题 × 平台，逐个检测
        4. 对每条结果做规则分析 + LLM 分析
        5. 计算 GEO 分数
        6. 生成报告
        """
        # 1. 加载任务
        task = await self._load_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        # 更新状态为 running
        task.status = "running"
        task.started_at = datetime.utcnow()
        await self.db.commit()

        try:
            # 2. 加载关联数据
            brand = task.brand
            questions = await self._load_questions(task.question_group_id, task.max_questions)
            engines = await self._load_engines(task.get_engine_ids_list())

            competitors = [
                {
                    "name": c.name,
                    "aliases": c.get_aliases_list(),
                }
                for c in brand.competitors
            ]

            brand_aliases = brand.get_aliases_list()
            brand_keywords = brand.get_keywords_list()

            # 3. 执行检测
            total = len(questions) * len(engines)
            task.total_questions = total
            task.total_platforms = len(engines)
            await self.db.commit()

            completed = 0
            all_results = []

            for engine in engines:
                for question in questions:
                    result = await self._detect_single(
                        task_id=task_id,
                        engine=engine,
                        question=question,
                        brand=brand,
                        brand_aliases=brand_aliases,
                        competitors=competitors,
                    )
                    all_results.append(result)
                    completed += 1
                    task.completed_questions = completed
                    await self.db.commit()

            # 4. 生成报告
            report = await self._generate_report(task_id, brand.id, all_results)
            
            # 5. 更新任务状态
            task.status = "completed"
            task.completed_at = datetime.utcnow()
            await self.db.commit()

            # 6. 记录历史
            await self._record_history(brand.id, report.id)

            return task

        except Exception as e:
            task.status = "failed"
            task.completed_at = datetime.utcnow()
            await self.db.commit()
            raise e

    async def _load_task(self, task_id: int) -> CheckTask | None:
        result = await self.db.execute(
            select(CheckTask)
            .options(
                selectinload(CheckTask.brand).selectinload(Brand.competitors),
                selectinload(CheckTask.brand).selectinload(Brand.question_groups),
            )
            .where(CheckTask.id == task_id)
        )
        return result.scalar_one_or_none()

    async def _load_questions(self, group_id: int, max_questions: int | None = None) -> list[Question]:
        stmt = (
            select(Question)
            .where(Question.group_id == group_id, Question.is_active == True)
            .order_by(Question.priority.desc())
        )
        if max_questions:
            stmt = stmt.limit(max_questions)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _load_engines(self, engine_ids: list[int] | None = None) -> list[AIEngine]:
        stmt = select(AIEngine).where(AIEngine.is_active == True)
        if engine_ids:
            stmt = stmt.where(AIEngine.id.in_(engine_ids))
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def _detect_single(
        self,
        task_id: int,
        engine: AIEngine,
        question: Question,
        brand: Brand,
        brand_aliases: list[str],
        competitors: list[dict],
    ) -> CheckResult:
        """单次检测：调用 AI → 规则分析 → LLM 分析 → 保存结果"""
        provider = VolcEngineProvider(api_key=engine.api_key, base_url=engine.base_url)
        
        # 1. 调用 AI
        response = await provider.ask(
            question=question.text,
            model=engine.model_id,
            temperature=engine.temperature,
            max_tokens=engine.max_tokens,
        )

        # 2. 保存原始结果
        check_result = CheckResult(
            task_id=task_id,
            question_id=question.id,
            engine_id=engine.id,
            raw_answer=response.answer,
            model_version=response.model,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            total_tokens=response.total_tokens,
            latency_ms=response.latency_ms,
            error_message=response.error,
        )
        self.db.add(check_result)
        await self.db.flush()

        if not response.error:
            # 3. 规则分析（确定性）
            rule_result = analyze_rules(
                answer=response.answer,
                brand_name=brand.name,
                brand_aliases=brand_aliases,
                competitors=competitors,
            )

            # 4. LLM 二次分析（仅当品牌被提及或有内容可分析时）
            from app.config import settings as cfg
            llm_result = await llm_analyze(
                provider=provider,
                answer=response.answer,
                question=question.text,
                brand_name=brand.name,
                brand_aliases=brand_aliases,
                selling_points=brand.selling_points or "",
                competitors=competitors,
                model=cfg.deepseek_model,  # 从配置读取分析模型
            )

            # 5. 保存分析结果
            analysis = AnalysisResult(
                result_id=check_result.id,
                brand_mentioned=rule_result.brand_mentioned,
                brand_mentions=rule_result.brand_mentions,
                brand_alias_hit=rule_result.brand_alias_hit,
                brand_position=rule_result.brand_position,
                brand_position_ratio=rule_result.brand_position_ratio,
                competitor_mentions=json.dumps(rule_result.competitor_mentions),
                sentiment=llm_result.sentiment,
                sentiment_score=llm_result.sentiment_score,
                is_recommended=llm_result.is_recommended,
                recommendation_strength=llm_result.recommendation_strength,
                answer_summary=llm_result.answer_summary,
                improvement_suggestion=llm_result.improvement_suggestion,
                missing_topics=llm_result.missing_topics,
                reason=llm_result.reason,
                analysis_llm_version="deepseek-chat-v3-5-20250601",
            )
            self.db.add(analysis)

        await self.db.commit()
        return check_result

    async def _generate_report(
        self,
        task_id: int,
        brand_id: int,
        results: list[CheckResult],
    ) -> GEOReport:
        """生成 GEO 报告"""
        result_rows = await self.db.execute(
            select(CheckResult)
            .options(selectinload(CheckResult.analysis))
            .where(CheckResult.task_id == task_id)
        )
        results = list(result_rows.scalars().all())

        # 加载所有分析结果
        analyses = []
        brand_hit_count = 0
        positive_count = 0
        neutral_count = 0
        negative_count = 0
        brand_positions = []

        all_scores = []

        for result in results:
            if result.analysis:
                analyses.append(result.analysis)
                if result.analysis.brand_mentioned:
                    brand_hit_count += 1
                if result.analysis.sentiment == "positive":
                    positive_count += 1
                elif result.analysis.sentiment == "neutral":
                    neutral_count += 1
                elif result.analysis.sentiment == "negative":
                    negative_count += 1
                if result.analysis.brand_position and result.analysis.brand_position != "not_found":
                    brand_positions.append(result.analysis.brand_position)

        total = len(results)
        hit_rate = brand_hit_count / total if total > 0 else 0

        # 计算平均位置
        if brand_positions:
            pos_count = {p: brand_positions.count(p) for p in set(brand_positions)}
            avg_pos = max(pos_count, key=pos_count.get)
        else:
            avg_pos = "未出现"

        # 计算总体评分
        brand_hit_rate_score = hit_rate * 40  # 简化的总分计算

        report = GEOReport(
            task_id=task_id,
            brand_id=brand_id,
            overall_score=round(brand_hit_rate_score * 2.5, 1),  # 简化：命中率占大部分权重
            brand_hit_rate=round(hit_rate, 3),
            total_questions=total,
            total_platforms=len(set(r.engine_id for r in results)),
            brand_hit_count=brand_hit_count,
            brand_miss_count=total - brand_hit_count,
            positive_count=positive_count,
            neutral_count=neutral_count,
            negative_count=negative_count,
            avg_brand_position=avg_pos,
            summary=f"品牌在 {brand_hit_count}/{total} 个问题中被提及，命中率 {hit_rate:.0%}",
            model_version="v1.0",
        )
        self.db.add(report)
        await self.db.commit()
        await self.db.refresh(report)
        return report

    async def _record_history(self, brand_id: int, report_id: int):
        """记录历史分数"""
        result = await self.db.execute(
            select(GEOReport).where(GEOReport.id == report_id)
        )
        report = result.scalar_one()
        history = ScoreHistory(
            brand_id=brand_id,
            report_id=report_id,
            overall_score=report.overall_score,
            brand_hit_rate=report.brand_hit_rate,
        )
        self.db.add(history)
        await self.db.commit()
