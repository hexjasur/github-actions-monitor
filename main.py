import os
import sys
import html
import json
import argparse
import requests
from datetime import datetime

# Local .env fayli bo'lsa uni o'qish (ixtiyoriy)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from ai import analyze_run

# Windows konsolida emoji chiqarish uchun
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Konfiguratsiya va sozlamalar
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
NOTIFY_ON_SUCCESS = os.getenv("NOTIFY_ON_SUCCESS", "false").lower() in ("true", "1", "yes")

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "last_seen_runs.json")

def get_headers():
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

def is_rate_limited(res) -> bool:
    """GitHub API so'rov limiti tugaganmi."""
    if res.status_code == 429:
        return True
    return res.status_code == 403 and (
        res.headers.get("x-ratelimit-remaining") == "0" or "retry-after" in res.headers
    )

RATE_LIMIT_TEXT = "⚠️ <b>GitHub API limiti tugadi.</b> Tekshiruv to'liq bajarilmadi, keyinroq qayta urinib ko'ring."

def send_telegram(text: str) -> bool:
    """Telegramga HTML formatida xabar yuborish."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[OGOHLANTIRISH] Telegram token yoki Chat ID belgilanmagan!")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    try:
        res = requests.post(url, json=payload, timeout=15)
        if res.status_code == 200:
            return True
        print(f"Telegram yuborishda xato ({res.status_code}): {res.text}")
    except Exception as e:
        # Istisno matnida bot tokenli URL bo'lishi mumkin, shuning uchun faqat turini chiqaramiz
        print(f"Telegram tarmoq xatosi: {type(e).__name__}")
    return False

def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_state(state: dict):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
    except Exception as e:
        print(f"Holatni saqlashda xato: {e}")

def get_failed_step_details(repo_full_name: str, run_id: int) -> str:
    """Xato bergan aniq job va qadam (step) nomini aniqlash."""
    headers = get_headers()
    jobs_url = f"https://api.github.com/repos/{repo_full_name}/actions/runs/{run_id}/jobs"
    try:
        res = requests.get(jobs_url, headers=headers, timeout=15)
        if res.status_code == 200:
            data = res.json()
            for job in data.get("jobs", []):
                if job.get("conclusion") == "failure":
                    job_name = job.get("name", "Job")
                    # Failed stepni topish
                    for step in job.get("steps", []):
                        if step.get("conclusion") == "failure":
                            return f"Job: {job_name}, Step: {step.get('name')}"
                    return f"Job: {job_name}"
        elif is_rate_limited(res):
            return "Aniqlanmadi (GitHub API limiti tugagan)"
    except Exception:
        pass
    return "Noma'lum qadam"

def build_message(repo_full_name: str, run: dict, failed_step: str, analysis: str) -> str:
    """Telegram uchun HTML xabar tuzish."""
    esc = lambda v: html.escape(str(v), quote=True)
    conclusion = run.get("conclusion")
    title = {
        "success": "✅ <b>Workflow muvaffaqiyatli yakunlandi</b>",
        "failure": "🚨 <b>GitHub Actions xatoligi!</b>",
        "timed_out": "⏱ <b>Workflow vaqti tugadi</b>",
        "startup_failure": "🚨 <b>Workflow ishga tushmadi</b>",
    }.get(conclusion, f"ℹ️ <b>Workflow: {esc(conclusion)}</b>")
    commit_msg = ((run.get("head_commit") or {}).get("message") or "Commit xabari yo'q").split("\n")[0]
    created_at = run.get("created_at", "").replace("Z", "").replace("T", " ")

    lines = [
        title, "",
        f"📁 <b>Repo:</b> <code>{esc(repo_full_name)}</code>",
        f"⚙️ <b>Workflow:</b> <code>{esc(run.get('name', 'Workflow'))}</code>",
        f"🌿 <b>Branch:</b> <code>{esc(run.get('head_branch'))}</code>",
        f"👤 <b>Muallif:</b> {esc((run.get('actor') or {}).get('login', 'Nomalum'))}",
        f"💬 <b>Commit:</b> <i>{esc(commit_msg[:200])}</i>",
    ]
    if failed_step:
        lines.append(f"❌ <b>Xato qismi:</b> {esc(failed_step)}")
    lines.append(f"🕒 <b>Vaqt:</b> <code>{esc(created_at)}</code>")
    if analysis:
        # Telegram limiti 4096 belgi
        lines += ["", "💡 <b>AI tahlili:</b>", esc(analysis[:2500])]
    lines += ["", f'🔗 <a href="{esc(run.get("html_url"))}">Loglarni ochish</a>']
    return "\n".join(lines)

def analyze_one(repo_full_name: str, send: bool) -> int:
    """Bitta reponing oxirgi tugagan runini tahlil qilish (holat faylini o'zgartirmaydi)."""
    res = requests.get(
        f"https://api.github.com/repos/{repo_full_name}/actions/runs?status=completed&per_page=1",
        headers=get_headers(), timeout=20,
    )
    if res.status_code != 200:
        print(f"GitHub API xatosi ({res.status_code})")
        return 1
    runs = res.json().get("workflow_runs", [])
    if not runs:
        print("Bu repoda tugagan workflow run topilmadi.")
        return 1

    run = runs[0]
    analysis = analyze_run(repo_full_name, run, get_headers())
    print(f"Repo: {repo_full_name}\nWorkflow: {run.get('name')}\nNatija: {run.get('conclusion')}\n{run.get('html_url')}\n")
    print(analysis or "AI tahlili olinmadi (GEMINI_API_KEY ni tekshiring).")
    if send:
        send_telegram(build_message(repo_full_name, run, "", analysis))
    return 0 if analysis else 1

def run_agent():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Workflowlarni tekshirish boshlandi...")
    
    if not GITHUB_TOKEN:
        print("[XATO] GITHUB_TOKEN mavjud emas! .env faylini to'ldiring.")
        return

    state = load_state()
    headers = get_headers()

    # Foydalanuvchining barcha repolarini olish (shaxsiy + a'zo bo'lgan)
    repos_url = "https://api.github.com/user/repos?per_page=100&sort=updated"
    try:
        repos_res = requests.get(repos_url, headers=headers, timeout=20)
    except Exception as e:
        print(f"GitHub API bilan bog'lanishda xato: {e}")
        return

    if is_rate_limited(repos_res):
        print("[XATO] GitHub API limiti tugadi.")
        send_telegram(RATE_LIMIT_TEXT)
        return

    if repos_res.status_code != 200:
        print(f"GitHub API xatosi ({repos_res.status_code}): {repos_res.text}")
        return

    repos = repos_res.json()
    print(f"Jami {len(repos)} ta repository topildi.")

    new_runs_count = 0

    for repo in repos:
        repo_full_name = repo["full_name"]
        
        # Ushbu repo uchun oxirgi 3 ta run ni olish
        runs_url = f"https://api.github.com/repos/{repo_full_name}/actions/runs?per_page=3"
        try:
            runs_res = requests.get(runs_url, headers=headers, timeout=15)
            if is_rate_limited(runs_res):
                print("[XATO] GitHub API limiti tugadi.")
                send_telegram(RATE_LIMIT_TEXT)
                break
            if runs_res.status_code != 200:
                continue
            own_run = os.getenv("GITHUB_RUN_ID", "")
            runs_data = [r for r in runs_res.json().get("workflow_runs", []) if str(r["id"]) != own_run]
        except Exception:
            continue

        if not runs_data:
            continue

        latest_run = runs_data[0]
        run_id = latest_run["id"]
        status = latest_run.get("status")          # completed, queued, in_progress
        conclusion = latest_run.get("conclusion")  # success, failure, cancelled, timed_out

        last_known = state.get(repo_full_name, {})
        # Oldingi saqlangan run_id va conclusion bilan solishtiramiz
        if isinstance(last_known, int):
            last_known_id = last_known
            last_known_conclusion = None
        else:
            last_known_id = last_known.get("id")
            last_known_conclusion = last_known.get("conclusion")

        # Faqat run tugagan bo'lsa (completed) yoki yangi bo'lsa tekshiramiz
        is_new_run = (last_known_id != run_id)
        status_changed = (last_known_id == run_id and last_known_conclusion != conclusion and status == "completed")

        if is_new_run or status_changed:
            new_runs_count += 1
            # Ommaviy repoda Actions loglari hammaga ko'rinadi: private nomlarni yashiramiz
            label = "(private repo)" if repo.get("private") else repo_full_name
            failed = conclusion in ("failure", "timed_out", "startup_failure")

            if failed or (conclusion == "success" and NOTIFY_ON_SUCCESS):
                failed_step = get_failed_step_details(repo_full_name, run_id) if failed else ""
                analysis = analyze_run(repo_full_name, latest_run, headers)
                print(f"[AI] tahlil {'tayyor' if analysis else 'olinmadi'}")
                print(f"{'Xatolik' if failed else 'Muvaffaqiyatli run'}: {label}")
                if not send_telegram(build_message(repo_full_name, latest_run, failed_step, analysis)):
                    # Yuborilmadi: holatni saqlamaymiz, keyingi safar qayta urinamiz
                    continue

            # Yangi holatni eslab qolamiz
            state[repo_full_name] = {
                "id": run_id,
                "status": status,
                "conclusion": conclusion
            }

    save_state(state)
    print(f"Tekshirish tugadi. Yangilangan workflowlar soni: {new_runs_count}")

def main():
    parser = argparse.ArgumentParser(description="GitHub Actions monitor")
    parser.add_argument("--analyze", metavar="OWNER/REPO", help="bitta reponing oxirgi runini AI tahlil qilish")
    parser.add_argument("--send", action="store_true", help="--analyze natijasini Telegramga ham yuborish")
    args = parser.parse_args()
    if args.analyze:
        sys.exit(analyze_one(args.analyze, args.send))
    run_agent()

if __name__ == "__main__":
    main()
