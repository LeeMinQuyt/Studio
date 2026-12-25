"""One isolated process per job, with atomic progress updates."""
import json
import sys
from pathlib import Path
from studio_pipeline import produce
from projects import product, prepare_series

ROOT = Path(__file__).resolve().parent


def main(job_id):
    jobfile = ROOT / 'data' / 'jobs' / (job_id + '.json')
    work = ROOT / 'data' / 'work' / job_id
    work.mkdir(parents=True, exist_ok=True)

    def update(**fields):
        job = json.loads(jobfile.read_text(encoding='utf-8'))
        job.update(fields)
        temporary = jobfile.with_suffix('.tmp')
        temporary.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(jobfile)
        return job

    try:
        job = update(status='Đang bắt đầu')
        handler = {'product': product, 'series': prepare_series}.get(job.get('kind'), produce)
        handler(job, work, update)
    except Exception as exc:
        message = str(exc)[:500] if isinstance(exc, ValueError) else 'Lỗi xử lý ' + type(exc).__name__ + '. Tài sản đã tạo được giữ trong thư mục dự án.'
        update(status='Lỗi', message=message)


if __name__ == '__main__':
    main(sys.argv[1])
