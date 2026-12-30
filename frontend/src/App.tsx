import { useEffect, useRef, useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import {
  Home, MonitorDown, ListVideo, Music, RefreshCw, ListChecks,
  History, Settings as SettingsIcon, Info, Sun, Moon,
} from "lucide-react";
import { api, Settings } from "./api";
import HomePage from "./pages/Home";
import VideoPage from "./pages/Video";
import PlaylistPage from "./pages/Playlist";
import AudioPage from "./pages/Audio";
import ConverterPage from "./pages/Converter";
import ManagerPage from "./pages/Manager";
import HistoryPage from "./pages/History";
import SettingsPage from "./pages/Settings";
import AboutPage from "./pages/About";

const NAV = [
  { to: "/", icon: Home, label: "Home" },
  { to: "/video", icon: MonitorDown, label: "Video Downloader" },
  { to: "/playlist", icon: ListVideo, label: "Playlist Downloader" },
  { to: "/audio", icon: Music, label: "Audio Downloader" },
  { to: "/converter", icon: RefreshCw, label: "Format Converter" },
  { to: "/manager", icon: ListChecks, label: "Download Manager" },
  { to: "/history", icon: History, label: "Download History" },
  { to: "/settings", icon: SettingsIcon, label: "Settings" },
  { to: "/about", icon: Info, label: "About" },
];

export interface LiveState { tasks: Record<number, any>; tick: number }

export function useLiveTasks(): LiveState {
  const [state, setState] = useState<LiveState>({ tasks: {}, tick: 0 });
  const esRef = useRef<EventSource | null>(null);
  useEffect(() => {
    const es = new EventSource("/api/events");
    esRef.current = es;
    es.onmessage = (ev) => {
      try {
        const e = JSON.parse(ev.data);
        setState((s) => {
          const tasks = { ...s.tasks };
          if (e.type === "progress" || (e.type === "task" && e.task)) {
            const t = e.task || e;
            tasks[t.id] = t;
          } else if (e.type === "task_done" && e.task) {
            tasks[e.id] = e.task;
          }
          return { tasks, tick: s.tick + 1 };
        });
      } catch {}
    };
    return () => es.close();
  }, []);
  return state;
}

export default function App() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const live = useLiveTasks();

  useEffect(() => {
    api.settings().then((s) => {
      setSettings(s);
      const t = (s.theme === "light" ? "light" : "dark") as "dark" | "light";
      setTheme(t);
      document.documentElement.classList.toggle("light", t === "light");
    }).catch(() => {});
  }, []);

  const toggleTheme = async () => {
    const t = theme === "dark" ? "light" : "dark";
    setTheme(t);
    document.documentElement.classList.toggle("light", t === "light");
    try { await api.saveSettings({ theme: t }); } catch {}
  };

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">▶ YouTube Downloader Pro</div>
        {NAV.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.to === "/"}
            className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
            <n.icon /><span className="lbl">{n.label}</span>
          </NavLink>
        ))}
        <div className="sidebar-footer">v1.0 · local-first</div>
      </aside>
      <main className="main">
        <div className="row" style={{ justifyContent: "flex-end", marginBottom: 8 }}>
          <button className="btn sm" onClick={toggleTheme}>
            {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>
        <Routes>
          <Route path="/" element={<HomePage live={live} />} />
          <Route path="/video" element={<VideoPage live={live} settings={settings} />} />
          <Route path="/playlist" element={<PlaylistPage live={live} settings={settings} />} />
          <Route path="/audio" element={<AudioPage live={live} settings={settings} />} />
          <Route path="/converter" element={<ConverterPage live={live} settings={settings} />} />
          <Route path="/manager" element={<ManagerPage live={live} />} />
          <Route path="/history" element={<HistoryPage live={live} />} />
          <Route path="/settings" element={<SettingsPage settings={settings} onSave={setSettings} />} />
          <Route path="/about" element={<AboutPage />} />
        </Routes>
      </main>
    </div>
  );
}
