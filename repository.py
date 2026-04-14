import os
import json
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

class PaperRepository:
    """
    本地论文仓库的状态管理。
    负责递归扫描指定目录下的论文文件，并提供“增量更新”（自上次扫描以来新增/修改）的列表。
    """

    @dataclass(frozen=True)
    class FileMeta:
        rel_path: str
        abs_path: str
        size_bytes: int
        mtime: float
        ctime: float

    def __init__(self, repo_dir: str, state_file: str = ".email_sage_state.json"):
        self.repo_dir = repo_dir
        self.state_file = os.path.join(repo_dir, state_file)
        
        if not os.path.exists(self.repo_dir):
            os.makedirs(self.repo_dir)

    def _load_state(self) -> dict:
        if os.path.exists(self.state_file):
            with open(self.state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "version": 1,
            "last_scan_ts": 0.0,
            "known_files": {},
        }

    def _save_state(self, state: dict):
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4)

    def _iter_files(self, exts: Optional[List[str]] = None) -> List["PaperRepository.FileMeta"]:
        exts_norm: Optional[List[str]] = None
        if exts:
            exts_norm = [e.lower() if e.startswith(".") else f".{e.lower()}" for e in exts]

        metas: List[PaperRepository.FileMeta] = []
        for root, _, files in os.walk(self.repo_dir):
            for fname in files:
                if fname == os.path.basename(self.state_file):
                    continue
                ext = os.path.splitext(fname)[1].lower()
                if exts_norm and ext not in exts_norm:
                    continue
                abs_path = os.path.join(root, fname)
                rel_path = os.path.relpath(abs_path, self.repo_dir)
                try:
                    stat = os.stat(abs_path)
                    metas.append(
                        PaperRepository.FileMeta(
                            rel_path=rel_path.replace("\\", "/"),
                            abs_path=abs_path,
                            size_bytes=stat.st_size,
                            mtime=stat.st_mtime,
                            ctime=stat.st_ctime,
                        )
                    )
                except OSError:
                    continue
        return metas

    def snapshot(self, exts: Optional[List[str]] = None) -> List["PaperRepository.FileMeta"]:
        """
        返回仓库文件快照（递归扫描）。
        """
        return self._iter_files(exts=exts)

    def check_for_updates(self, exts: Optional[List[str]] = None) -> List["PaperRepository.FileMeta"]:
        """
        与上次扫描状态比对，返回新增/修改的文件列表，并更新 last_scan_ts 与 known_files。
        """
        state = self._load_state()
        known_files: Dict[str, Any] = state.get("known_files", {}) or {}
        last_scan_ts = float(state.get("last_scan_ts", 0.0) or 0.0)

        current = self._iter_files(exts=exts)
        updates: List[PaperRepository.FileMeta] = []

        for meta in current:
            prev = known_files.get(meta.rel_path)
            if not prev:
                updates.append(meta)
                continue
            try:
                prev_mtime = float(prev.get("mtime", 0.0))
                prev_size = int(prev.get("size_bytes", -1))
            except Exception:
                prev_mtime = 0.0
                prev_size = -1
            if meta.mtime > prev_mtime + 1e-6 or meta.size_bytes != prev_size:
                updates.append(meta)

        new_known = {
            meta.rel_path: {"mtime": meta.mtime, "size_bytes": meta.size_bytes, "ctime": meta.ctime}
            for meta in current
        }
        state["version"] = 1
        state["known_files"] = new_known
        state["last_scan_ts"] = time.time()
        state["prev_last_scan_ts"] = last_scan_ts
        self._save_state(state)

        return updates

    def get_prev_last_scan_ts(self) -> float:
        state = self._load_state()
        return float(state.get("prev_last_scan_ts", 0.0) or 0.0)
