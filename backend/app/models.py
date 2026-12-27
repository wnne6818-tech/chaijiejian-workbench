from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .config import DEFAULT_DISCLAIMER_TEXT
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    author = Column(String(120), default="")
    category = Column(String(60), default="中医养生", index=True)
    sub_tags = Column(JSON, default=list)
    target_audience = Column(String(200), default="45-70岁注重健康与家庭修养的中老年群体")
    price = Column(Float, default=39.8)
    commission_rate = Column(Float, default=0.4)
    selling_points = Column(JSON, default=list)
    golden_quotes = Column(JSON, default=list)
    pain_points = Column(JSON, default=list)
    toc_outline = Column(Text, default="")
    # Each excerpt: {"id": str, "chapter": str, "title": str, "content": str, "tags": list[str]}
    source_excerpts = Column(JSON, default=list)
    cover_url = Column(String(500), default="")
    product_link = Column(String(500), default="")
    owner_tag = Column(String(60), default="主理人")
    status = Column(String(40), default="active")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

    rewrite_projects = relationship("RewriteProject", back_populates="book")


class BenchmarkAccount(Base):
    __tablename__ = "benchmark_accounts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, index=True)
    wechat_id = Column(String(120), default="")
    category = Column(String(60), default="中医养生", index=True)
    followers = Column(Integer, default=0)
    avg_likes = Column(Integer, default=0)
    avg_shares = Column(Integer, default=0)
    avg_views = Column(Integer, default=0)
    est_gmv_30d = Column(Float, default=0.0)
    source_platform = Column(String(60), default="视频号")
    tags = Column(JSON, default=list)
    status = Column(String(40), default="active")
    last_synced_at = Column(DateTime, nullable=True)
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

    videos = relationship("BenchmarkVideo", back_populates="account")


class CollectionRule(Base):
    __tablename__ = "collection_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    rule_mode = Column(String(40), default="low_follower_gem")  # low_follower_gem / top_seller_tracker / custom
    enabled = Column(Boolean, default=True)
    source_type = Column(String(40), default="demo_radar")  # demo_radar / external_api / webhook
    endpoint_url = Column(String(500), default="")
    request_headers = Column(JSON, default=dict)
    categories = Column(JSON, default=list)
    min_followers = Column(Integer, default=0)
    max_followers = Column(Integer, default=500000)
    min_likes = Column(Integer, default=0)
    min_shares = Column(Integer, default=0)
    min_favorites = Column(Integer, default=0)
    min_gmv_30d = Column(Float, default=0.0)
    min_price = Column(Float, default=0.0)
    max_price = Column(Float, default=300.0)
    min_virality_score = Column(Float, default=60.0)
    keywords = Column(JSON, default=list)
    has_product_cart = Column(Boolean, default=True)
    schedule_cron = Column(String(60), default="0 8 * * *")
    last_run_at = Column(DateTime, nullable=True)
    last_matched_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class BenchmarkVideo(Base):
    __tablename__ = "benchmark_videos"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("benchmark_accounts.id", ondelete="SET NULL"), nullable=True)
    rule_id = Column(Integer, ForeignKey("collection_rules.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(300), nullable=False, index=True)
    author_name = Column(String(120), default="")
    category = Column(String(60), default="中医养生", index=True)
    video_url = Column(String(500), default="")
    cover_url = Column(String(500), default="")
    duration_sec = Column(Float, default=60.0)
    publish_time = Column(String(60), default="")
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    favorites = Column(Integer, default=0)
    est_sales = Column(Integer, default=0)
    est_gmv = Column(Float, default=0.0)
    book_price = Column(Float, default=39.8)
    has_cart = Column(Boolean, default=True)
    book_mentioned = Column(String(200), default="")
    transcript = Column(Text, default="")
    transcript_source = Column(String(40), default="manual")  # seed / radar / csv_import / asr / webhook / manual
    virality_score = Column(Float, default=0.0, index=True)
    status = Column(String(40), default="new", index=True)  # new / analyzed / rewritten / archived
    raw_meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)

    account = relationship("BenchmarkAccount", back_populates="videos")
    analyses = relationship("CopyAnalysis", back_populates="video", cascade="all, delete-orphan")


class CopyAnalysis(Base):
    __tablename__ = "copy_analyses"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("benchmark_videos.id", ondelete="CASCADE"), nullable=False)
    hook_type = Column(String(60), default="痛点直击")
    hook_text = Column(Text, default="")
    hook_score = Column(Float, default=80.0)
    target_persona = Column(Text, default="")
    social_currency = Column(Text, default="")
    emotion_curve = Column(JSON, default=list)
    structure_segments = Column(JSON, default=list)
    reusable_formula = Column(Text, default="")
    formula_template = Column(Text, default="")
    winning_factors = Column(JSON, default=list)
    compliance_risks = Column(JSON, default=dict)
    overall_score = Column(Float, default=82.0)
    model_used = Column(String(120), default="demo-guoxue-analyzer")
    created_at = Column(DateTime, default=utcnow)

    video = relationship("BenchmarkVideo", back_populates="analyses")


class PhraseBrick(Base):
    __tablename__ = "phrase_bricks"

    id = Column(Integer, primary_key=True, index=True)
    brick_type = Column(String(40), default="hook", index=True)  # hook / transition / proof / cta / disclaimer
    category = Column(String(60), default="中医养生", index=True)
    title = Column(String(160), nullable=False)
    content = Column(Text, nullable=False)
    source_video_id = Column(Integer, ForeignKey("benchmark_videos.id", ondelete="SET NULL"), nullable=True)
    source_analysis_id = Column(Integer, ForeignKey("copy_analyses.id", ondelete="SET NULL"), nullable=True)
    tags = Column(JSON, default=list)
    usage_count = Column(Integer, default=0)
    score = Column(Float, default=85.0)
    is_compliant = Column(Boolean, default=True)
    owner_tag = Column(String(60), default="主理人")
    created_at = Column(DateTime, default=utcnow)


class RewriteProject(Base):
    __tablename__ = "rewrite_projects"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(240), nullable=False)
    source_video_id = Column(Integer, ForeignKey("benchmark_videos.id", ondelete="SET NULL"), nullable=True)
    analysis_id = Column(Integer, ForeignKey("copy_analyses.id", ondelete="SET NULL"), nullable=True)
    book_id = Column(Integer, ForeignKey("books.id", ondelete="SET NULL"), nullable=True)
    cited_excerpts = Column(JSON, default=list)
    rewrite_mode = Column(String(60), default="cross_book_clone")
    angle_style = Column(String(120), default="温和节气科普")
    target_duration_sec = Column(Integer, default=65)
    voice_style = Column(String(80), default="zh-CN-YunjianNeural")
    visual_style = Column(String(60), default="seasonal_herbs")
    style_anchor = Column(Text, default="暖光东方书房色调，留白透气，文字清晰不遮挡")
    negative_prompt = Column(Text, default="")
    full_script = Column(Text, default="")
    similarity_score = Column(Float, default=0.0)
    overlap_phrases = Column(JSON, default=list)
    compliance_score = Column(Float, default=100.0)
    compliance_issues = Column(JSON, default=list)
    has_high_risk = Column(Boolean, default=False)
    hook_variants = Column(JSON, default=list)
    storyboard_scenes = Column(JSON, default=list)
    senior_mode = Column(Boolean, default=True)
    show_disclaimer = Column(Boolean, default=True)
    disclaimer_text = Column(String(240), default=DEFAULT_DISCLAIMER_TEXT)
    owner_tag = Column(String(60), default="主理人")
    status = Column(String(40), default="scripted")  # draft / scripted / assets_ready / rendered / published
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    book = relationship("Book", back_populates="rewrite_projects")
    render_jobs = relationship("RenderJob", back_populates="project", cascade="all, delete-orphan")


class RenderJob(Base):
    __tablename__ = "render_jobs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("rewrite_projects.id", ondelete="CASCADE"), nullable=False)
    output_type = Column(String(40), default="mp4")  # mp4 / jianying_draft
    status = Column(String(40), default="pending")  # pending / running / completed / failed
    progress = Column(Integer, default=0)
    config = Column(JSON, default=dict)
    output_url = Column(String(500), default="")
    jianying_zip_url = Column(String(500), default="")
    duration_sec = Column(Float, default=0.0)
    file_size_bytes = Column(Integer, default=0)
    error_message = Column(Text, default="")
    logs = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)

    project = relationship("RewriteProject", back_populates="render_jobs")


class PublishRecord(Base):
    __tablename__ = "publish_records"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("rewrite_projects.id", ondelete="SET NULL"), nullable=True)
    book_id = Column(Integer, ForeignKey("books.id", ondelete="SET NULL"), nullable=True)
    render_job_id = Column(Integer, ForeignKey("render_jobs.id", ondelete="SET NULL"), nullable=True)
    account_name = Column(String(120), default="主力国学书房号")
    hook_type = Column(String(80), default="痛点直击")
    visual_style = Column(String(60), default="seasonal_herbs")
    published_at = Column(String(40), default="")
    views = Column(Integer, default=0)
    completion_rate = Column(Float, default=0.0)
    likes = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    favorites = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    product_clicks = Column(Integer, default=0)
    orders = Column(Integer, default=0)
    gmv = Column(Float, default=0.0)
    commission_income = Column(Float, default=0.0)
    owner_tag = Column(String(60), default="主理人")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class ProviderSetting(Base):
    __tablename__ = "provider_settings"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(40), unique=True, nullable=False, index=True)  # llm / image / tts / asr / collector
    provider_name = Column(String(80), default="")
    base_url = Column(String(500), default="")
    api_key = Column(String(500), default="")
    model_name = Column(String(160), default="")
    extra_config = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class CollectionRunLog(Base):
    __tablename__ = "collection_run_logs"

    id = Column(Integer, primary_key=True, index=True)
    rule_id = Column(Integer, ForeignKey("collection_rules.id", ondelete="SET NULL"), nullable=True)
    source = Column(String(80), default="demo_radar")
    fetched_count = Column(Integer, default=0)
    matched_count = Column(Integer, default=0)
    saved_count = Column(Integer, default=0)
    status = Column(String(40), default="completed")
    summary = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
