from datetime import datetime, timedelta
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.storage import init_db, insert_email, insert_classification

emails = [
    ("msg001", "2025-03-10", "recruiter@example.com", "Junior AI Engineer gesucht", "Wir suchen einen Junior AI Engineer für unser Team in Berlin..."),
    ("msg002", "2025-03-15", "jobs@techfirm.de", "Senior Full-Stack Developer (m/w/d)", "Du hast 5+ Jahre Erfahrung mit React und Node.js..."),
    ("msg003", "2025-04-01", "hr@startup.io", "Werkstudent Webentwicklung", "Wir bieten eine Werkstudentenstelle im Bereich Web Development..."),
    ("msg004", "2025-04-12", "noreply@newsletter.com", "Dein wöchentlicher Newsletter", "Hier sind die neuesten Nachrichten aus der Tech-Welt..."),
    ("msg005", "2025-04-20", "talent@aicompany.de", "Entry-Level ML Engineer", "Frisch von der Uni? Wir suchen Berufseinsteiger im ML-Bereich..."),
    ("msg006", "2025-05-03", "careers@bigcorp.de", "Anwendungsentwickler Java (Senior)", "Für unser Frankfurter Büro suchen wir einen erfahrenen Anwendungsentwickler..."),
    ("msg007", "2025-05-14", "recruiting@agency.com", "Junior Frontend Developer", "Kenntnisse in Vue.js oder React sind von Vorteil..."),
    ("msg008", "2025-05-28", "jobs@consulting.de", "AI Engineer - LLM Applications", "Erfahrung mit LangChain, RAG-Pipelines und Prompt Engineering..."),
]

classifications = [
    ("msg001", "junior",          "AI Engineer",           0.92),
    ("msg002", "senior",          "Full-Stack Developer",  0.88),
    ("msg003", "working-student", "Web Developer",         0.95),
    # msg004 is not a job offer — no classification row
    ("msg005", "entry-level",     "ML Engineer",           0.85),
    ("msg006", "senior",          "Anwendungsentwickler",  0.79),
    ("msg007", "junior",          "Frontend Developer",    0.91),
    ("msg008", "mid-level",       "AI Engineer",           0.83),
]

def seed():
    init_db()
    id_map = {}
    for msg_id, date, sender, subject, body in emails:
        eid = insert_email(msg_id, date, sender, subject, body)
        id_map[msg_id] = eid
        print(f"  inserted email {msg_id} → id {eid}")

    for msg_id, level, category, confidence in classifications:
        insert_classification(id_map[msg_id], level, category, confidence)
        print(f"  classified {msg_id}: {level} / {category}")

    print(f"\nDone. {len(emails)} emails, {len(classifications)} classifications.")

if __name__ == "__main__":
    seed()