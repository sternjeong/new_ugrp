"""Wires the account, mail, events, LLM, Q&A and admin pieces together from `.local/` config files.

Every file is optional: without mail.json mail is held in the outbox, without llm_worker_token the AI guide is off,
without admin_token the admin API answers 404.
"""
import json
from pathlib import Path
import secrets

from . import errors
from .accounts import Accounts
from .admin_api import AdminAPI
from .analytics import Analytics, Quota, RequestStats, SearchLog
from .events import Events
from .survey import Survey
from .feedback import Feedback
from .llm_jobs import LLMJobs
from .mailer import Mailer
from .notifier import Notifier
from .privacy import load_slots
from .qna import LabQnA
from .research_guide import Chunks, LabPapers, ResearchGuide, WikiTerms


def _secret(path):
    """Server secret for keyed hashes; created once and kept in .local/ (never committed)."""
    if path is None:
        return secrets.token_hex(32)
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip()


def _read(path):
    return Path(path).read_text().strip() if path and Path(path).is_file() and Path(path).read_text().strip() else None


class Platform:
    def __init__(self, store, catalog, data_dir=None, local_dir=None, broker=None, base_url='https://3mincurri.duckdns.org'):
        local = Path(local_dir) if local_dir else None
        errors.configure(store)
        cfg = lambda name: (local / name) if local else None
        self.secret = _secret(cfg('secret'))
        self.privacy_slots = load_slots(cfg('privacy.json'))
        site = json.loads(cfg('site.json').read_text()) if local and cfg('site.json').is_file() else {}
        self.mailer = Mailer(store, cfg('mail.json'), site.get('base_url', base_url))
        self.accounts = Accounts(store, self.mailer, catalog, site.get('graduate_domains', ['postech.ac.kr']))
        self.events = Events(store, self.secret, cfg('experiments.json'))
        self.feedback = Feedback(store, catalog, self.secret, cfg('expansions.json'))
        self.llm = LLMJobs(store, _read(cfg('llm_worker_token')))
        papers = LabPapers(Path(data_dir) / 'papers.jsonl') if data_dir else LabPapers(Path('/nonexistent'))
        self.guide = ResearchGuide(catalog, papers, Chunks(Path(data_dir) / 'search_chunks.jsonl' if data_dir else None))
        self.llm.register('guide', self.guide.validate)
        self.guide.terms = WikiTerms(store)
        self.llm.register('summary', self.guide.validate_summary)
        self.llm.register('wiki', self.guide.validate_wiki)
        self.llm.register('wiki_pre', self.guide.validate_wiki)
        self.llm.register('evidence', self.guide.validate_evidence)
        self.llm.register('oneliner', self.guide.validate_oneliner)
        from .rag import reasons
        self.llm.register(reasons.KIND, reasons.validate)
        self.requests = RequestStats(store, self.secret)
        self.searches = SearchLog(store, self.secret)
        self.quota = Quota(store, self.secret, cfg('ai_limits.json'))
        self.analytics = Analytics(store, catalog, self.requests, self.searches, self.quota)
        self.qna = LabQnA(store, catalog)
        self.notifier = Notifier(store, self.mailer)
        with store.db() as db:  # the new-paper alert feature was removed: drop its tables and bookkeeping
            db.execute('DROP TABLE IF EXISTS watches')
            db.execute('DROP TABLE IF EXISTS watch_papers')
            db.execute("DELETE FROM meta WHERE key='watch_last_run'")
        self.admin = AdminAPI(store, catalog, self.accounts, self.events, self.mailer, self.llm, self.guide,
                              broker, _read(cfg('admin_token')), site.get('backup_dir') or (local / 'backups' if local else None))
        self.survey = Survey(store, catalog, self.secret)
        self.admin.feedback = self.feedback
        self.admin.survey = self.survey
        self.admin.analytics = self.analytics

    def start(self):
        """Background threads: mail sender, notifier and the per-minute request counters."""
        self.mailer.start()
        self.requests.start()
        self.notifier.start()
