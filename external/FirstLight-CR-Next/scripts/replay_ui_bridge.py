"""Read-only replay review shortcut for the existing visual English UI."""
import argparse
import json
import os
import sys
from pathlib import Path


def latest_review(project):
    reports = project / 'reports' / 'replay-review'
    for path in sorted(reports.glob('*/review-report.json'), key=lambda p:p.stat().st_mtime, reverse=True):
        try:
            record = json.loads(path.read_text(encoding='utf-8-sig'))
            video = path.with_name('review.mp4')
            if (record.get('version') == 'Offline Replay Review V1'
                and record.get('recording_sha256_verified') is True
                and record.get('unified_report_sha256_verified') is True
                and record.get('live_game_connected') is False
                and record.get('actions_executed') == 0
                and isinstance(record.get('frames_rendered'), int)
                and record['frames_rendered'] > 0
                and video.is_file() and video.stat().st_size > 0):
                return video, record
        except (OSError, ValueError, TypeError):
            continue
    raise FileNotFoundError('No completed offline replay review found.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    stage = project / 'ui' / 'visual-english'
    settings = json.loads((stage / 'local-paths.json').read_text(encoding='utf-8-sig'))
    original = Path(settings['original']).resolve()
    os.environ['FIRSTLIGHT_VISUAL_ORIGINAL'] = str(original)
    os.environ['FIRSTLIGHT_VISUAL_STAGE'] = str(stage)
    bootstrap = str(stage / 'bootstrap')
    os.environ['PYTHONPATH'] = bootstrap + (os.pathsep + os.environ['PYTHONPATH'] if os.environ.get('PYTHONPATH') else '')
    sys.path[:0] = [bootstrap, str(original)]
    os.chdir(original)
    from visual_translation import install, VisualEnglishLoader
    import importlib.util
    install()
    for name in ('native_runner.user_interface', 'native_runner.visual_deck', 'native_runner.native_overlay'):
        spec = importlib.util.find_spec(name)
        if spec is None or not isinstance(spec.loader, VisualEnglishLoader):
            raise RuntimeError('Translation overlay missing: ' + name)
        spec.loader.get_code(name)
    video, record = latest_review(project)
    print('REPLAY REVIEW FOUND:', video)
    print('RENDERED FRAMES:', record['frames_rendered'])
    if args.check:
        print('REPLAY UI BRIDGE CHECK PASSED (GUI not opened)')
        return 0
    import native_runner.user_interface as ui
    from tkinter import messagebox
    original_init = ui.CRHarnessInterface.__init__

    def init_with_review(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        def open_review(event=None):
            try:
                video, report = latest_review(project)
                os.startfile(str(video))
                self._append_log(f'Opened offline review: {video.name} ({report["frames_rendered"]} frames).')
            except Exception as exc:
                messagebox.showerror('Offline Replay Review', str(exc), parent=self.root)
            return 'break'
        if self.root.bind('<F8>'):
            self._append_log('Replay Review shortcut not installed: F8 already bound.')
        else:
            self.root.bind('<F8>', open_review, add='+')
            self._append_log('Offline Replay Review: press F8 to open the latest completed review.')
    ui.CRHarnessInterface.__init__ = init_with_review
    return ui.main()


if __name__ == '__main__':
    raise SystemExit(main())
