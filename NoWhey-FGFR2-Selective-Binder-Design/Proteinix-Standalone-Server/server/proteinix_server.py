#!/usr/bin/env python3
import argparse
import html
import os
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
JOBS = {}
JOBS_LOCK = threading.Lock()


def safe_name(value, fallback):
    allowed = []
    for char in value.strip():
        if char.isalnum() or char in "._-":
            allowed.append(char)
        else:
            allowed.append("_")
    cleaned = "".join(allowed).strip("._")
    return cleaned or fallback


def write_yaml(job_id, form):
    chain = form.get("chain", ["A"])[0].strip() or "A"
    crop = form.get("crop", ["1-216"])[0].strip() or "1-216"
    hotspots_raw = form.get("hotspots", ["138,20,23"])[0]
    hotspots = [int(x.strip()) for x in hotspots_raw.replace(" ", ",").split(",") if x.strip()]
    binder_length = int(form.get("binder_length", ["50"])[0])
    task_name = safe_name(form.get("task_name", [f"job_{job_id}"])[0], f"job_{job_id}")

    yaml_path = ROOT / "inputs" / f"{task_name}.yaml"
    yaml_text = (
        f"task_name: {task_name}\n\n"
        "target:\n"
        "  file: targets/1DJS.cif\n"
        "  chains:\n"
        f"    {chain}:\n"
        f"      crop: [\"{crop}\"]\n"
        f"      hotspots: [{', '.join(str(x) for x in hotspots)}]\n\n"
        f"binder_length: {binder_length}\n"
    )
    yaml_path.write_text(yaml_text)
    return yaml_path, task_name


def run_job(job_id, form):
    yaml_path, task_name = write_yaml(job_id, form)
    preset = form.get("preset", ["extended"])[0]
    n_sample = form.get("n_sample", ["10"])[0]
    dtype = form.get("dtype", ["bf16"])[0]
    deepspeed = form.get("deepspeed", ["True"])[0]
    out_dir = ROOT / "runs" / task_name
    log_path = ROOT / "logs" / f"{task_name}.log"
    debug_dir = ROOT / "runs" / f"{task_name}_debug"

    commands = [
        [str(ROOT / "bin" / "run_pxdesign.sh"), "check-input", "--yaml", str(yaml_path.relative_to(ROOT))],
        [str(ROOT / "bin" / "run_pxdesign.sh"), "parse-target", "--yaml", str(yaml_path.relative_to(ROOT)), "-o", str(debug_dir.relative_to(ROOT))],
        [
            str(ROOT / "bin" / "run_pxdesign.sh"),
            "pipeline",
            "--preset",
            preset,
            "-i",
            str(yaml_path.relative_to(ROOT)),
            "-o",
            str(out_dir.relative_to(ROOT)),
            "--N_sample",
            str(n_sample),
            "--dtype",
            dtype,
            "--use_fast_ln",
            "True",
            "--use_deepspeed_evo_attention",
            deepspeed,
        ],
    ]

    with JOBS_LOCK:
        JOBS[job_id].update(
            status="running",
            task_name=task_name,
            yaml=str(yaml_path.relative_to(ROOT)),
            output=str(out_dir.relative_to(ROOT)),
            debug=str(debug_dir.relative_to(ROOT)),
            log=str(log_path.relative_to(ROOT)),
            started=time.strftime("%Y-%m-%d %H:%M:%S"),
        )

    return_code = 0
    with log_path.open("w") as log:
        for cmd in commands:
            log.write("$ " + " ".join(cmd) + "\n")
            log.flush()
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, text=True)
            return_code = proc.wait()
            if return_code != 0:
                break

    with JOBS_LOCK:
        JOBS[job_id]["status"] = "finished" if return_code == 0 else "failed"
        JOBS[job_id]["return_code"] = return_code
        JOBS[job_id]["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 2rem; max-width: 960px; }}
    label {{ display: block; margin: 0.8rem 0 0.2rem; font-weight: 600; }}
    input, select {{ width: 100%; max-width: 420px; padding: 0.45rem; }}
    button {{ margin-top: 1rem; padding: 0.55rem 0.9rem; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 1.5rem; }}
    th, td {{ border: 1px solid #ddd; padding: 0.5rem; text-align: left; }}
    pre {{ background: #f6f6f6; padding: 1rem; overflow: auto; }}
  </style>
</head>
<body>
{body}
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.respond(self.index())
        elif parsed.path.startswith("/logs/"):
            name = unquote(parsed.path.removeprefix("/logs/"))
            path = (ROOT / "logs" / name).resolve()
            if ROOT not in path.parents or not path.is_file():
                self.send_error(404)
                return
            self.respond_text(path.read_text(errors="replace"))
        elif parsed.path.startswith("/jobs/"):
            job_id = parsed.path.removeprefix("/jobs/")
            self.respond(self.job_page(job_id))
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/run":
            self.send_error(404)
            return
        length = int(self.headers.get("content-length", "0"))
        form = parse_qs(self.rfile.read(length).decode())
        job_id = uuid.uuid4().hex[:12]
        with JOBS_LOCK:
            JOBS[job_id] = {"status": "queued", "created": time.strftime("%Y-%m-%d %H:%M:%S")}
        thread = threading.Thread(target=run_job, args=(job_id, form), daemon=True)
        thread.start()
        self.send_response(303)
        self.send_header("Location", f"/jobs/{job_id}")
        self.end_headers()

    def index(self):
        rows = []
        with JOBS_LOCK:
            for job_id, job in reversed(list(JOBS.items())):
                task = html.escape(job.get("task_name", job_id))
                status = html.escape(job.get("status", "unknown"))
                rows.append(f"<tr><td><a href='/jobs/{job_id}'>{task}</a></td><td>{status}</td><td>{html.escape(job.get('created', ''))}</td></tr>")
        jobs_table = "<table><tr><th>Task</th><th>Status</th><th>Created</th></tr>" + "".join(rows) + "</table>" if rows else "<p>No jobs submitted in this server process.</p>"
        body = f"""
<h1>Proteinix / PXDesign Local Server</h1>
<form method="post" action="/run">
  <label>Task name</label>
  <input name="task_name" value="1DJS_A0_binder50">
  <label>Input chain</label>
  <input name="chain" value="A">
  <label>Crop, PXDesign label_seq_id range</label>
  <input name="crop" value="1-216">
  <label>Hotspots, comma separated</label>
  <input name="hotspots" value="138,20,23">
  <label>Binder length</label>
  <input name="binder_length" value="50" type="number">
  <label>Preset</label>
  <select name="preset">
    <option value="extended" selected>extended</option>
    <option value="preview">preview</option>
  </select>
  <label>N_sample</label>
  <input name="n_sample" value="10" type="number">
  <label>Dtype</label>
  <select name="dtype">
    <option value="bf16" selected>bf16</option>
    <option value="fp32">fp32</option>
  </select>
  <label>use_deepspeed_evo_attention</label>
  <select name="deepspeed">
    <option value="True" selected>True</option>
    <option value="False">False</option>
  </select>
  <button type="submit">Run PXDesign</button>
</form>
{jobs_table}
"""
        return page("Proteinix / PXDesign Local Server", body)

    def job_page(self, job_id):
        with JOBS_LOCK:
            job = JOBS.get(job_id)
        if not job:
            return page("Job not found", "<h1>Job not found</h1><p><a href='/'>Back</a></p>")
        log_link = ""
        if "log" in job:
            log_name = quote(Path(job["log"]).name)
            log_link = f"<p><a href='/logs/{log_name}'>Log</a></p>"
        body = "<h1>PXDesign Job</h1><dl>"
        for key, value in job.items():
            body += f"<dt>{html.escape(str(key))}</dt><dd>{html.escape(str(value))}</dd>"
        body += f"</dl>{log_link}<p><a href='/'>Back</a></p>"
        return page("PXDesign Job", body)

    def respond(self, body):
        data = body.encode()
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def respond_text(self, body):
        data = body.encode()
        self.send_response(200)
        self.send_header("content-type", "text/plain; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
