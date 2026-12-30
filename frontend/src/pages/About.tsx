export default function AboutPage() {
  return (
    <div>
      <h1>About</h1>
      <div className="sub">YouTube Downloader Pro v1.0</div>
      <div className="card" style={{ maxWidth: 720 }}>
        <p>
          A local-first desktop-style downloader for YouTube videos, audio tracks,
          playlists, subtitles, and media conversion — powered by{" "}
          <b>yt-dlp</b> and <b>FFmpeg</b>.
        </p>
        <h2>Features</h2>
        <ul className="small" style={{ lineHeight: 1.9, paddingLeft: 18 }}>
          <li>Single video downloads up to 4K with format & quality selection</li>
          <li>Full playlist downloads with per-video selection and index ranges</li>
          <li>Audio extraction (MP3, M4A, WAV, FLAC, Opus) with metadata & artwork</li>
          <li>Subtitle/caption download in SRT, VTT and more</li>
          <li>FFmpeg format converter for local media files</li>
          <li>Concurrent queue with pause / resume / retry / cancel</li>
          <li>Real-time progress, speed and ETA via Server-Sent Events</li>
          <li>SQLite history with search, filter, sort and CSV/JSON export</li>
          <li>Automatic folder organization, duplicate protection, queue recovery</li>
        </ul>
        <h2>Requirements</h2>
        <ul className="small" style={{ lineHeight: 1.9, paddingLeft: 18 }}>
          <li><code>yt-dlp</code> and <code>ffmpeg</code> on PATH (brew install yt-dlp ffmpeg)</li>
          <li>Python 3.10+ backend · Node 18+ for the frontend dev server</li>
        </ul>
        <h2>Legal notice</h2>
        <p className="small muted">
          This tool is intended for downloading content you are legally authorized
          to obtain. Respect copyright, YouTube's Terms of Service, and local laws.
          DRM-protected, private, or access-restricted content is not supported.
        </p>
      </div>
    </div>
  );
}
