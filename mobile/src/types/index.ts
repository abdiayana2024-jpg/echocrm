export type WarmthLevel = 'hot' | 'warm' | 'cold';
export type PriorityLevel = 'high' | 'medium' | 'low';
export type FollowUpStatus = 'pending' | 'completed' | 'snoozed';
export type ChannelType = 'email' | 'sms' | 'whatsapp' | 'call' | 'linkedin';

export interface User {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Contact {
  id: number;
  name: string;
  company: string;
  role: string;
  email: string;
  phone: string;
  tags: string[];
  warmth: WarmthLevel;
  notes: string;
  last_contacted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Interaction {
  id: number;
  contact_id: number;
  channel: string;
  summary: string;
  raw_transcript: string;
  occurred_at: string;
  created_at: string;
}

export interface FollowUp {
  id: number;
  contact_id: number | null;
  contact_name: string | null;
  contact_email: string | null;
  contact_phone: string | null;
  title: string;
  due_at: string;
  priority: PriorityLevel;
  status: FollowUpStatus;
  draft_subject: string;
  draft_message: string;
  channel: ChannelType;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface VoiceProcessResult {
  saved: boolean;
  provider: string;
  contact_created: boolean;
  contact: Contact;
  interaction: Interaction;
  followup: FollowUp;
}

export interface DashboardSummary {
  stats: {
    total_contacts: number;
    hot_contacts: number;
    pending_followups: number;
    overdue_followups: number;
    completed_this_week: number;
    due_today_cutoff: string;
  };
  upcoming_followups: FollowUp[];
  recent_contacts: Contact[];
}
