from datetime import datetime
import json
from sqlalchemy import String, Text, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    aliases: Mapped[str | None] = mapped_column(Text, default=None)  # JSON 数组
    website: Mapped[str | None] = mapped_column(String(500), default=None)
    industry: Mapped[str | None] = mapped_column(String(100), default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)  # 产品/服务简介
    selling_points: Mapped[str | None] = mapped_column(Text, default=None)  # 核心卖点
    target_users: Mapped[str | None] = mapped_column(Text, default=None)
    target_regions: Mapped[str | None] = mapped_column(String(500), default=None)  # 逗号分隔
    keywords: Mapped[str | None] = mapped_column(Text, default=None)  # JSON 数组
    authority_links: Mapped[str | None] = mapped_column(Text, default=None)  # JSON 数组
    ambiguity_notes: Mapped[str | None] = mapped_column(Text, default=None)  # 歧义说明
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    competitors: Mapped[list["Competitor"]] = relationship(
        "Competitor", back_populates="brand", cascade="all, delete-orphan"
    )
    question_groups: Mapped[list["QuestionGroup"]] = relationship(
        "QuestionGroup", back_populates="brand", cascade="all, delete-orphan"
    )
    check_tasks: Mapped[list["CheckTask"]] = relationship(
        "CheckTask", back_populates="brand"
    )

    def get_aliases_list(self) -> list[str]:
        if not self.aliases:
            return []
        try:
            return json.loads(self.aliases)
        except Exception:
            return []

    def get_keywords_list(self) -> list[str]:
        if not self.keywords:
            return []
        try:
            return json.loads(self.keywords)
        except Exception:
            return []

    def get_authority_links_list(self) -> list[str]:
        if not self.authority_links:
            return []
        try:
            return json.loads(self.authority_links)
        except Exception:
            return []


class Competitor(Base):
    __tablename__ = "competitors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    aliases: Mapped[str | None] = mapped_column(Text, default=None)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id"), nullable=False)
    website: Mapped[str | None] = mapped_column(String(500), default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    brand: Mapped["Brand"] = relationship("Brand", back_populates="competitors")

    def get_aliases_list(self) -> list[str]:
        if not self.aliases:
            return []
        try:
            return json.loads(self.aliases)
        except Exception:
            return []

    def get_all_names(self) -> list[str]:
        return [self.name] + self.get_aliases_list()


from app.models.question import QuestionGroup
from app.models.task import CheckTask
