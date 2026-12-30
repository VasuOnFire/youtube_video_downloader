// Shared API client + types
export interface Settings {
  download_dir: string;
  max_concurrent: number;
  default_video_quality: string;
  default_audio_format: string;
  audio_bitrate: string;
  auto_retry: boolean;
  max_retries: number;
  rate_limit_kbps: number;
  theme: string;
  notifications: boolean;
  filename_template: string;
  skip_completed: boolean;
  auto_queue: boolean;
  organize_folders: boolean;
  subtitle_format: string;
  subtitle_langs: string;
  presets: any[];
}

export interface Task {
  id: number;
  kind: string;
  url: string;
  title: string | null;
  status: string;
  progress: number;
  downloaded_bytes: number;
  total_bytes: number;
  speed: number;
  eta: number;
  filepath: string | null;
  thumbnail: string | null;
  error: string | null;
  playlist_id: number | null;
  item_index: number | null;
  options: any;
  retries: number;
  created_at: number;
  updated_at: number;
}

export interface VideoInfo {
  id: string; title: string; description: string; channel: string;
  duration: number | null; upload_date: string | null; thumbnail: string;
  duration_string?: string; webpage_url?: string;
  qualities: { label: string; value: string; height: number | null }[];
  formats: any[]; audio_formats: any[];
  subtitles: string[]; automatic_captions: string[];
  view_count?: number; is_live?: boolean;
}

export interface PlaylistInfo {
  id: string; title: string; channel: string; thumbnail: string;
  url: string; item_count: number;
  entries: { index: number; id: string; title: string; url: string;
             duration: number | null; thumbnail: string }[];
}

export interface DetectResult {
  ok: boolean; type?: string; url_type?: string; kind?: string;
  video_id?: string; playlist_id?: string; url?: string;
  title?: string; count_hint?: number; error?: string; warning?: string;
}

async function req<T>(path: string, opts: RequestInit = {}): Promise<T> {
  const r = await fetch(path, {
    headers: {
      ...(opts.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...opts.headers,
    },
    ...opts,
  });
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch {}
    throw new ApiError(msg, r.status);
  }
  return r.json();
}

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
  }
}

export const api = {
  login: (password: string) =>
    req<{ ok: boolean }>("/api/auth/login", {
      method: "POST", body: JSON.stringify({ password }),
    }),
  health: () => req<any>("/api/health"),
  stats: () => req<any>("/api/stats"),
  disk: () => req<any>("/api/disk"),
  settings: () => req<Settings>("/api/settings"),
  saveSettings: (s: Partial<Settings>) =>
    req<Settings>("/api/settings", { method: "PUT", body: JSON.stringify(s) }),
  detect: (url: string) =>
    req<DetectResult>(`/api/detect?url=${encodeURIComponent(url)}`),
  video: (url: string) =>
    req<VideoInfo>(`/api/video?url=${encodeURIComponent(url)}`),
  playlist: (url: string, max = 10000) =>
    req<PlaylistInfo>(`/api/playlist?url=${encodeURIComponent(url)}&max_items=${max}`),
  createDownloads: (items: any[]) =>
    req<any>("/api/downloads", { method: "POST", body: JSON.stringify({ items }) }),
  tasks: (params = "") => req<Task[]>(`/api/tasks${params}`),
  history: (params = "") => req<Task[]>(`/api/history${params}`),
  cancel: (id: number) => req(`/api/tasks/${id}/cancel`, { method: "POST" }),
  pause: (id: number) => req(`/api/tasks/${id}/pause`, { method: "POST" }),
  resume: (id: number) => req(`/api/tasks/${id}/resume`, { method: "POST" }),
  retry: (id: number) => req(`/api/tasks/${id}/retry`, { method: "POST" }),
  remove: (id: number, deleteFile = false) =>
    req(`/api/tasks/${id}?delete_file=${deleteFile}`, { method: "DELETE" }),
  open: (id: number) => req(`/api/tasks/${id}/open`, { method: "POST" }),
  reveal: (id: number) => req(`/api/tasks/${id}/reveal`, { method: "POST" }),
  playlistDownload: (body: any) =>
    req<any>("/api/playlists/download", { method: "POST", body: JSON.stringify(body) }),
  playlists: () => req<any[]>("/api/playlists"),
  importUrls: (text: string, kind = "video", options: any = {}) =>
    req<any>("/api/import", { method: "POST", body: JSON.stringify({ text, kind, options }) }),
  importFile: async (file: File, kind = "video") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("kind", kind);
    return req<any>(`/api/import/file?kind=${kind}`, { method: "POST", body: fd });
  },
  convertFormats: () => req<any>("/api/convert/formats"),
  convertPath: (body: any) =>
    req<any>("/api/convert", { method: "POST", body: JSON.stringify(body) }),
  convertFile: async (file: File, opts: any) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<any>("/api/convert", { method: "POST", body: fd });
  },
  browseFiles: () => req<any>("/api/files/browse"),
};

export function fmtBytes(n?: number | null): string {
  if (!n && n !== 0) return "—";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0, v = n;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(v >= 100 || i === 0 ? 0 : 1)} ${u[i]}`;
}

export function fmtSpeed(bps?: number | null): string {
  if (!bps) return "0 B/s";
  return fmtBytes(bps) + "/s";
}

export function fmtDuration(sec?: number | null): string {
  if (!sec) return "";
  sec = Math.floor(sec);
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
           : `${m}:${String(s).padStart(2, "0")}`;
}
