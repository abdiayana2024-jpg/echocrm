import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import {
  AuthResponse,
  Contact,
  DashboardSummary,
  FollowUp,
  Interaction,
  User,
  VoiceProcessResult,
  WarmthLevel,
} from '../types';

const TOKEN_KEY = '@echocrm_token';
const API_URL_KEY = '@echocrm_api_url';

// Android emulator maps host localhost to 10.0.2.2; iOS simulator & web use localhost
const DEFAULT_API_URL =
  Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://localhost:8000';

let cachedToken: string | null = null;
let cachedBaseUrl: string | null = null;

export async function getApiBaseUrl(): Promise<string> {
  if (cachedBaseUrl) return cachedBaseUrl;
  const saved = await AsyncStorage.getItem(API_URL_KEY);
  cachedBaseUrl = saved || DEFAULT_API_URL;
  return cachedBaseUrl;
}

export async function setApiBaseUrl(url: string): Promise<void> {
  const cleaned = url.trim().replace(/\/+$/, '');
  cachedBaseUrl = cleaned;
  await AsyncStorage.setItem(API_URL_KEY, cleaned);
}

export async function getAuthToken(): Promise<string | null> {
  if (cachedToken) return cachedToken;
  cachedToken = await AsyncStorage.getItem(TOKEN_KEY);
  return cachedToken;
}

export async function setAuthToken(token: string | null): Promise<void> {
  cachedToken = token;
  if (token) {
    await AsyncStorage.setItem(TOKEN_KEY, token);
  } else {
    await AsyncStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const baseUrl = await getApiBaseUrl();
  const token = await getAuthToken();

  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const resp = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers,
  });

  if (resp.status === 204) {
    return undefined as unknown as T;
  }

  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const message =
      typeof data?.detail === 'string'
        ? data.detail
        : `Request failed (${resp.status})`;
    throw new Error(message);
  }
  return data as T;
}

export const api = {
  health: () => request<{ status: string; ai_provider: string }>('/health'),

  register: (email: string, full_name: string, password: string) =>
    request<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, full_name, password }),
    }),

  login: (email: string, password: string) =>
    request<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<User>('/api/auth/me'),

  getDashboard: () => request<DashboardSummary>('/api/dashboard/summary'),

  processVoiceTranscript: (transcript: string) =>
    request<VoiceProcessResult>('/api/voice/process', {
      method: 'POST',
      body: JSON.stringify({ transcript, auto_save: true }),
    }),

  uploadVoiceAudio: async (uri: string, fallbackTranscript = '') => {
    const form = new FormData();
    form.append('audio', {
      uri,
      name: 'voice_note.m4a',
      type: 'audio/m4a',
    } as unknown as Blob);
    if (fallbackTranscript.trim()) {
      form.append('fallback_transcript', fallbackTranscript.trim());
    }
    return request<VoiceProcessResult>('/api/voice/upload', {
      method: 'POST',
      body: form,
    });
  },

  listContacts: (q = '', warmth = '') => {
    const params = new URLSearchParams();
    if (q.trim()) params.append('q', q.trim());
    if (warmth) params.append('warmth', warmth);
    const qs = params.toString();
    return request<{ items: Contact[] }>(`/api/contacts${qs ? `?${qs}` : ''}`);
  },

  createContact: (payload: {
    name: string;
    company?: string;
    role?: string;
    email?: string;
    phone?: string;
    tags?: string[];
    warmth?: WarmthLevel;
    notes?: string;
  }) =>
    request<Contact>('/api/contacts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getContactDetail: (id: number) =>
    request<{
      contact: Contact;
      interactions: Interaction[];
      followups: FollowUp[];
    }>(`/api/contacts/${id}`),

  deleteContact: (id: number) =>
    request<void>(`/api/contacts/${id}`, { method: 'DELETE' }),

  listFollowUps: (status = '') =>
    request<{ items: FollowUp[] }>(
      `/api/followups${status ? `?status=${encodeURIComponent(status)}` : ''}`
    ),

  completeFollowUp: (id: number) =>
    request<FollowUp>(`/api/followups/${id}/complete`, { method: 'POST' }),

  snoozeFollowUp: (id: number, days = 2) =>
    request<FollowUp>(`/api/followups/${id}/snooze`, {
      method: 'POST',
      body: JSON.stringify({ days }),
    }),

  deleteFollowUp: (id: number) =>
    request<void>(`/api/followups/${id}`, { method: 'DELETE' }),
};
