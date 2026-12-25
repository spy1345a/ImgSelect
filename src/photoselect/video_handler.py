import subprocess

from flask import Response, send_file
from imageio_ffmpeg import get_ffmpeg_exe

from .scanner import checked_stat

MIME = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime",
    ".webm": "video/webm", ".ogv": "video/ogg", ".mkv": "video/x-matroska",
}

# Exclude playlists and other demuxers that can open additional files.
DEMUXERS = (
    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,asf,flv,ogg,mpeg,mpegvideo,"
    "mpegts,mxf,dv,rm,mjpeg,h264,hevc,ivf,yuv4mpegpipe,wtv,nut"
)


def video_preview(path, convert):
    checked_stat(path)
    if not convert:
        return send_file(path, mimetype=MIME.get(path.suffix.lower(), "application/octet-stream"))

    command = [
        get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
        "-protocol_whitelist", "file", "-format_whitelist", DEMUXERS, "-i", str(path),
        "-map", "0:V:0", "-map", "0:a:0?", "-vf", "scale='min(1920,iw)':-2",
        "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "6",
        "-pix_fmt", "yuv420p", "-b:v", "3M", "-c:a", "libopus", "-ac", "2",
        "-f", "webm", "pipe:1",
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def stop():
        # Release the encoder even when the reviewer skips mid-stream.
        with process:
            if process.poll() is None:
                process.kill()

    chunks = iter(lambda: process.stdout.read1(64 * 1024), b"")
    response = Response(chunks, mimetype="video/webm")
    response.call_on_close(stop)
    return response
