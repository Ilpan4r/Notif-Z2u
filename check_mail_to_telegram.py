import imaplib
import email
import os
import html
import requests
from email.header import decode_header
from bs4 import BeautifulSoup

IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")
EMAIL_USER = os.getenv("irpanscnd@gmail.com")
EMAIL_PASS = os.getenv("syfg isna uplf krvs ")  # App Password Gmail (disarankan)
BOT_TOKEN = os.getenv("8444813501:AAHfsLSc_jQSDYs7odyGekCNXooB_-XgvTc")
CHAT_ID = os.getenv("8317310352")

# contoh filter kamu
FROM_FILTER = os.getenv("FROM_FILTER", "supports@supports.z2u.com")


def send_to_telegram(message: str) -> None:
    safe_message = html.escape(message)
    chunks = [safe_message[i:i+4000] for i in range(0, len(safe_message), 4000)]

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for idx, chunk in enumerate(chunks, start=1):
        r = requests.post(url, data={"chat_id": CHAT_ID, "text": chunk, "parse_mode": "HTML"}, timeout=30)
        print(f"[TELEGRAM] {r.status_code} | Part {idx}/{len(chunks)} | len={len(chunk)}")
        r.raise_for_status()


def clean_body(msg) -> str:
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = (part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue

            payload = part.get_payload(decode=True)
            if not payload:
                continue

            if ctype == "text/plain":
                body = payload.decode(errors="ignore")
                break
            elif ctype == "text/html" and not body:
                soup = BeautifulSoup(payload.decode(errors="ignore"), "html.parser")
                body = soup.get_text()
    else:
        payload = msg.get_payload(decode=True) or b""
        if msg.get_content_type() == "text/html":
            soup = BeautifulSoup(payload.decode(errors="ignore"), "html.parser")
            body = soup.get_text()
        else:
            body = payload.decode(errors="ignore")

    return body.strip()


def decode_mime_header(value: str) -> str:
    if not value:
        return ""
    parts = decode_header(value)
    out = []
    for text, enc in parts:
        if isinstance(text, bytes):
            out.append(text.decode(enc or "utf-8", errors="ignore"))
        else:
            out.append(text)
    return "".join(out)


def main():
    if not all([EMAIL_USER, EMAIL_PASS, BOT_TOKEN, CHAT_ID]):
        raise RuntimeError("Env belum lengkap: EMAIL_USER, EMAIL_PASS, BOT_TOKEN, CHAT_ID wajib ada.")

    print("[INFO] Connect IMAP...")
    mail = imaplib.IMAP4_SSL(IMAP_SERVER)
    mail.login(EMAIL_USER, EMAIL_PASS)
    mail.select("inbox")

    # UNSEEN + dari pengirim tertentu
    query = f'(UNSEEN FROM "{FROM_FILTER}")'
    status, messages = mail.search(None, query)
    if status != "OK":
        raise RuntimeError(f"IMAP search gagal: {status}")

    email_ids = messages[0].split()
    print(f"[INFO] Ditemukan {len(email_ids)} email baru (filter FROM={FROM_FILTER})")

    for e_id in email_ids:
        # PEEK biar nggak auto jadi Seen saat fetch
        res, msg_data = mail.fetch(e_id, "(BODY.PEEK[])")
        if res != "OK":
            print(f"[WARN] fetch gagal untuk id={e_id!r}")
            continue

        raw_msg = msg_data[0][1]
        msg = email.message_from_bytes(raw_msg)

        subject = decode_mime_header(msg.get("Subject", ""))
        from_ = decode_mime_header(msg.get("From", ""))
        body = clean_body(msg)

        notif = f"📩 Order Baru!\nFrom: {from_}\nSubject: {subject}\n\n{body}"
        print(f"[EMAIL] Forward ke Telegram: {subject}")
        send_to_telegram(notif)

        # setelah sukses kirim, tandai Seen supaya gak kekirim ulang di run berikutnya
        mail.store(e_id, "+FLAGS", "\\Seen")

    mail.logout()
    print("[DONE] Selesai.")


if __name__ == "__main__":
    main()
