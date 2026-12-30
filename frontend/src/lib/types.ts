export interface User {
  id: string;
  email: string;
  full_name: string;
  organization: string;
  created_at: string;
}

export interface TemplateSectionSchema {
  id: string;
  level: number;
  heading: string;
  para_index?: number;
  page?: number;
  has_page_break_before?: boolean;
  sample_excerpt?: string;
  word_count?: number;
  recommended_word_count?: number;
  has_tables?: boolean;
  tables?: Array<{
    column_count?: number;
    row_count?: number;
    headers?: string[];
    header_fill_hex?: string;
    style_name?: string;
  }>;
  purpose?: string;
  style?: Record<string, unknown>;
}

export interface TemplateAnalysis {
  source_format?: string;
  page_layout?: {
    page_width_in?: number;
    page_height_in?: number;
    orientation?: string;
    margin_top_in?: number;
    margin_bottom_in?: number;
    margin_left_in?: number;
    margin_right_in?: number;
    page_count?: number;
  };
  typography?: {
    body?: {
      font_name?: string;
      font_size_pt?: number;
      color_hex?: string;
      alignment?: string;
      line_spacing?: number;
    };
    heading_1?: {
      font_name?: string;
      font_size_pt?: number;
      color_hex?: string;
      bold?: boolean;
    };
    heading_2?: {
      font_name?: string;
      font_size_pt?: number;
      color_hex?: string;
      bold?: boolean;
    };
    heading_3?: {
      font_name?: string;
      font_size_pt?: number;
      color_hex?: string;
      bold?: boolean;
    };
    primary_accent_hex?: string;
    secondary_accent_hex?: string;
  };
  header_footer?: {
    different_first_page?: boolean;
    header?: {
      text?: string;
      has_page_number?: boolean;
      alignment?: string;
    };
    footer?: {
      text?: string;
      has_page_number?: boolean;
      alignment?: string;
    };
  };
  page_numbering?: {
    enabled?: boolean;
    location?: string;
    alignment?: string;
    format?: string;
  };
  cover_page?: {
    detected?: boolean;
    summary?: string;
    title_sample?: string;
    has_accent_banner?: boolean;
    accent_color_hex?: string;
    blocks?: Array<{ text?: string; font_size_pt?: number }>;
  };
  sections?: TemplateSectionSchema[];
  tables_summary?: Array<{
    column_count?: number;
    row_count?: number;
    headers?: string[];
    header_fill_hex?: string;
  }>;
  visual_elements?: {
    image_count?: number;
    table_count?: number;
  };
  writing_style?: {
    tone?: string;
    language?: string;
    voice?: string;
    formatting_notes?: string;
    total_words?: number;
    avg_section_words?: number;
  };
  ai_enriched?: boolean;
  ai_note?: string;
}

export interface Template {
  id: string;
  name: string;
  original_filename: string;
  file_format: string;
  file_size: number;
  page_count: number;
  preview_urls: string[];
  analysis_status: "processing" | "pending" | "analyzing" | "analyzed" | "confirmed" | "failed";
  analysis_progress: number;
  analysis_message: string;
  analysis: TemplateAnalysis;
  is_confirmed: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReportTable {
  caption: string;
  headers: string[];
  rows: string[][];
}

export interface ReportSection {
  id: string;
  level: number;
  heading: string;
  paragraphs: string[];
  bullets: string[];
  tables: ReportTable[];
  page_break_before: boolean;
  review_flags: string[];
}

export interface ReportContent {
  title?: string;
  subtitle?: string;
  author_details?: string;
  organization_details?: string;
  date_text?: string;
  missing_info_requests?: string[];
  sections?: ReportSection[];
}

export interface Report {
  id: string;
  template_id: string | null;
  template_name: string;
  title: string;
  topic: string;
  author_details: string;
  organization_details: string;
  raw_notes: string;
  additional_instructions: string;
  supporting_files: Array<{ filename: string; size: number; chars: number }>;
  status: "queued" | "generating" | "ready" | "failed";
  progress: number;
  progress_stage: string;
  error_message: string;
  content: ReportContent;
  preview_urls: string[];
  page_count: number;
  has_docx: boolean;
  has_pdf: boolean;
  created_at: string;
  updated_at: string;
}

export interface ActivityItem {
  id: string;
  action_type: string;
  entity_type: string;
  entity_id: string;
  title: string;
  details: string;
  created_at: string;
}

export interface DashboardOverview {
  stats: {
    total_templates: number;
    confirmed_templates: number;
    total_reports: number;
    ready_reports: number;
    total_pages_generated: number;
  };
  ai_configured: boolean;
  ai_provider: string;
  recent_templates: Array<{
    id: string;
    name: string;
    file_format: string;
    page_count: number;
    analysis_status: string;
    is_confirmed: boolean;
    created_at: string;
  }>;
  recent_reports: Array<{
    id: string;
    title: string;
    template_name: string;
    status: string;
    page_count: number;
    created_at: string;
  }>;
  recent_activity: ActivityItem[];
}

export interface SettingsData {
  ai_provider: "gemini" | "openai";
  gemini_model: string;
  openai_model: string;
  has_gemini_key: boolean;
  has_openai_key: boolean;
  gemini_key_masked: string;
  openai_key_masked: string;
  using_env_gemini_fallback: boolean;
  using_env_openai_fallback: boolean;
}
