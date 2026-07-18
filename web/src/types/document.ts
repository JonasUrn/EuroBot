export interface Document {
  id: string;
  enterprise_id: string;
  enterprise_level: boolean;
  project: string;
  user_id: string;
  filename: string;
  content_type: string;
  file_size: number;
  uploaded_at: string;
}

export interface DocumentWithContent extends Document {
  text_content: string;
  file_data: string;
}

export interface DocumentListResponse {
  documents: Document[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}
