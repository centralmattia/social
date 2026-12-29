"""Attende l'orario del prossimo post approvato, così esce puntuale.

Perché: GitHub Actions avvia le esecuzioni programmate (cron) in modo molto irregolare. Su questo repository
partono 2-4 volte al giorno, spesso con ore di ritardo: il 28/12 il reel delle 18:30 è uscito alle 00:44
perché la prima esecuzione dopo le 18:30 è partita alle 23:44 UTC.
Soluzione: ogni esecuzione che parte PRIMA dell'orario di un post `pending` (entro ATTESA_MAX_MINUTI) resta
in attesa fino a quell'orario; poi il workflow ricarica la coda da GitHub e pubblica.
Non pubblica niente da solo: legge queue.json + publish_state.json e dorme.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUEUE = Path(os.getenv("QUEUE_FILE", "queue.json"))
STATE = Path(os.getenv("STATE_FILE", "publish_state.json"))
ATTESA_MAX = timedelta(minutes=int(os.getenv("ATTESA_MAX_MINUTI", "330")))


def prossimo_orario(now):
    queue = json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else {"posts": []}
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    futuri = []
    for post in queue.get("posts", []):
        stato = state.get(post.get("id"), {}).get("status", post.get("status"))
        if stato != "pending":
            continue
        try:
            due = datetime.fromisoformat(str(post.get("due_at")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        if due <= now:
            return None  # c'è già un post scaduto: si pubblica subito, niente attesa
        futuri.append(due)
    futuri = [d for d in futuri if d - now <= ATTESA_MAX]
    return min(futuri) if futuri else None


def main():
    now = datetime.now(timezone.utc)
    due = prossimo_orario(now)
    if due is None:
        print("Nessun post da attendere: si procede subito.")
        return
    secondi = (due - now).total_seconds() + 20
    print(f"Prossimo post alle {due.isoformat()} (UTC): attendo {int(secondi // 60)} minuti.", flush=True)
    time.sleep(secondi)


if __name__ == "__main__":
    main()
