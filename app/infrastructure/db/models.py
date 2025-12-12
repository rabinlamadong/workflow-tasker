from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.schemas.common import ExecStatus


class Base(DeclarativeBase):
    pass


class WorkflowDefinition(Base):
    __tablename__ = "workflow_definitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_dag_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc), nullable=False
    )

    nodes: Mapped[List["NodeDefinition"]] = relationship(
        back_populates="workflow_definition", cascade="all, delete-orphan"
    )


class NodeDefinition(Base):
    __tablename__ = "node_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_definition_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), index=True
    )
    node_id: Mapped[str] = mapped_column(String(255), nullable=False)
    handler: Mapped[str] = mapped_column(String(64), nullable=False)
    dependencies: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    config: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    workflow_definition: Mapped[WorkflowDefinition] = relationship(back_populates="nodes")

    __table_args__ = (
        UniqueConstraint("workflow_definition_id", "node_id", name="uq_def_node"),
    )


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workflow_definition_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_definitions.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ExecStatus] = mapped_column(Enum(ExecStatus), default=ExecStatus.PENDING)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc), nullable=False
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc), onupdate=lambda: dt.datetime.now(dt.timezone.utc), nullable=False
    )


class NodeExecution(Base):
    __tablename__ = "node_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_executions.id", ondelete="CASCADE"), index=True
    )
    node_id: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ExecStatus] = mapped_column(Enum(ExecStatus), default=ExecStatus.PENDING)
    remaining_dependencies: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("execution_id", "node_id", name="uq_exec_node"),
        CheckConstraint("remaining_dependencies >= 0", name="ck_remaining_nonneg"),
    )
