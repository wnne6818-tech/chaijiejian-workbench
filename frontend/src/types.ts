export type PageKey =
  | "overview"
  | "books"
  | "collector"
  | "deconstruct"
  | "rewrite"
  | "studio"
  | "assets"
  | "analytics"
  | "settings";

export interface SourceExcerpt {
  id: string;
  chapter: string;
  title: string;
  content: string;
  tags?: string[];
}

export interface Book {
  id: number;
  title: string;
  author: string;
  category: string;
  sub_tags: string[];
  target_audience: string;
  price: number;
  commission_rate: number;
  est_commission: number;
  selling_points: string[];
  golden_quotes: string[];
  pain_points: string[];
  toc_outline: string;
  source_excerpts: SourceExcerpt[];
  cover_url: string;
  product_link: string;
  owner_tag: string;
  status: string;
  notes: string;
}

export interface BenchmarkAccount {
  id: number;
  name: string;
  wechat_id: string;
  category: string;
  followers: number;
  avg_likes: number;
  avg_shares: number;
  avg_views: number;
  est_gmv_30d: number;
  source_platform: string;
  tags: string[];
  status: string;
  notes: string;
}

export interface CollectionRule {
  id: number;
  name: string;
  rule_mode: string;
  enabled: boolean;
  source_type: string;
  endpoint_url: string;
  categories: string[];
  min_followers: number;
  max_followers: number;
  min_likes: number;
  min_shares: number;
  min_favorites: number;
  min_gmv_30d: number;
  min_price: number;
  max_price: number;
  min_virality_score: number;
  keywords: string[];
  has_product_cart: boolean;
  schedule_cron: string;
  last_run_at: string;
  last_matched_count: number;
}

export interface BenchmarkVideo {
  id: number;
  account_id: number | null;
  rule_id: number | null;
  title: string;
  author_name: string;
  category: string;
  video_url: string;
  cover_url: string;
  duration_sec: number;
  publish_time: string;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  favorites: number;
  est_sales: number;
  est_gmv: number;
  book_price: number;
  has_cart: boolean;
  book_mentioned: string;
  transcript: string;
  transcript_source: string;
  virality_score: number;
  status: string;
  created_at: string;
}

export interface ComplianceIssue {
  word: string;
  category: string;
  category_label: string;
  severity: "high" | "medium";
  reason: string;
  suggestion: string;
  count: number;
}

export interface CopyAnalysis {
  id: number;
  video_id: number;
  video_title: string;
  video_category: string;
  video_author: string;
  video_transcript: string;
  video_book: string;
  video_shares: number;
  video_favorites: number;
  video_likes: number;
  video_virality: number;
  hook_type: string;
  hook_text: string;
  hook_score: number;
  target_persona: string;
  social_currency: string;
  emotion_curve: { phase: string; emotion: string; intensity: number; excerpt: string }[];
  structure_segments: { stage: string; label: string; text: string; word_count: number; est_sec: number; purpose: string }[];
  reusable_formula: string;
  formula_template: string;
  winning_factors: string[];
  compliance_risks: { score: number; level: string; has_high_risk: boolean; issues: ComplianceIssue[] };
  overall_score: number;
  model_used: string;
}

export interface PhraseBrick {
  id: number;
  brick_type: string;
  category: string;
  title: string;
  content: string;
  source_video_id: number | null;
  source_analysis_id: number | null;
  tags: string[];
  usage_count: number;
  score: number;
  is_compliant: boolean;
  owner_tag: string;
}

export interface StoryboardScene {
  scene_no: number;
  stage: string;
  narration: string;
  duration_sec: number;
  visual_prompt: string;
  subtitle_highlight: string;
  motion: string;
  transition: string;
  image_url: string;
  audio_url: string;
  audio_duration_sec: number;
  image_status: string;
  audio_status: string;
  audio_provider?: string;
  image_provider?: string;
  is_book_card?: boolean;
}

export interface RewriteProject {
  id: number;
  title: string;
  source_video_id: number | null;
  analysis_id: number | null;
  book_id: number | null;
  book_title: string;
  book_category: string;
  book_price: number;
  book_cover_url: string;
  cited_excerpts: SourceExcerpt[];
  rewrite_mode: string;
  angle_style: string;
  target_duration_sec: number;
  voice_style: string;
  visual_style: string;
  style_anchor: string;
  negative_prompt: string;
  full_script: string;
  similarity_score: number;
  overlap_phrases: string[];
  compliance_score: number;
  compliance_issues: ComplianceIssue[];
  has_high_risk: boolean;
  hook_variants: string[];
  storyboard_scenes: StoryboardScene[];
  senior_mode: boolean;
  show_disclaimer: boolean;
  disclaimer_text: string;
  owner_tag: string;
  status: string;
  updated_at: string;
}

export interface RenderJob {
  id: number;
  project_id: number;
  project_title: string;
  output_type: string;
  status: "pending" | "running" | "completed" | "failed";
  progress: number;
  config: Record<string, any>;
  output_url: string;
  jianying_zip_url: string;
  duration_sec: number;
  file_size_bytes: number;
  error_message: string;
  logs: string;
  created_at: string;
  completed_at: string;
}

export interface BgmTrack {
  id: string;
  filename: string;
  label: string;
  mood: string;
  is_builtin: boolean;
  url: string;
  size_bytes: number;
}

export interface ProviderSetting {
  id: number;
  category: string;
  provider_name: string;
  base_url: string;
  has_api_key: boolean;
  api_key_masked: string;
  model_name: string;
  extra_config: Record<string, any>;
  is_active: boolean;
}

export interface PublishRecord {
  id: number;
  project_id: number | null;
  book_id: number | null;
  book_title: string;
  account_name: string;
  hook_type: string;
  visual_style: string;
  visual_style_label: string;
  published_at: string;
  views: number;
  completion_rate: number;
  likes: number;
  shares: number;
  favorites: number;
  comments: number;
  product_clicks: number;
  orders: number;
  gmv: number;
  commission_income: number;
  share_rate: number;
  ctr: number;
  cvr: number;
  owner_tag: string;
  notes: string;
}

export const CATEGORIES = ["中医养生", "食疗节气", "国学典籍", "历史智慧", "家风处世"];
