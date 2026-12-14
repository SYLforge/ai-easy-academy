"""End-to-end mock pipeline test in an isolated temporary workspace."""

import shutil
from pathlib import Path

from ai_academy.config import load_config
from ai_academy.pipeline import run_pipeline


def test_end_to_end_mock_shorts_pipeline(tmp_path: Path) -> None:
    src_cfg = load_config()
    cfg = src_cfg.model_copy(deep=True)
    cfg.root_dir = tmp_path

    # Copy minimal config, curriculum, prompts, assets, README
    for sub in ("config", "curriculum", "prompts"):
        shutil.copytree(src_cfg.root_dir / sub, tmp_path / sub)
    shutil.copytree(src_cfg.assets_dir / "audio", tmp_path / "assets" / "audio")
    if (src_cfg.assets_dir / "fonts").exists():
        shutil.copytree(src_cfg.assets_dir / "fonts", tmp_path / "assets" / "fonts")
    (tmp_path / "README.md").write_text(
        src_cfg.readme_path.read_text(encoding="utf-8"), encoding="utf-8"
    )

    summary = run_pipeline(
        cfg,
        lesson_id="L001",
        video_format="shorts",
        upload=False,
        mock=True,
    )
    assert summary.lesson_id == "L001"
    assert "shorts" in summary.rendered
    mp4 = Path(summary.rendered["shorts"].video_path)
    srt = Path(summary.rendered["shorts"].srt_path)
    assert mp4.exists() and mp4.stat().st_size > 10_000
    assert srt.exists() and "-->" in srt.read_text(encoding="utf-8")
    assert (tmp_path / summary.doc_path).exists()
    assert (tmp_path / summary.classroom_path).exists()
