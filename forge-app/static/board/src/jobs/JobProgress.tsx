import { useEffect, useState } from 'react';
import { getJob, type JobSummary } from '../api/client';

const POLL_MILLISECONDS = 2000;

type Props = {
  job: JobSummary;
  label: string;
  onFinished: () => void;
};

export function JobProgress({ job, label, onFinished }: Props) {
  const [progress, setProgress] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = () => {
      getJob(job.id)
        .then((current) => {
          if (!active) return;
          if (current.status === 'done' || current.status === 'failed') {
            onFinished();
            return;
          }
          setProgress(current.progress);
          timer = setTimeout(poll, POLL_MILLISECONDS);
        })
        .catch(() => {
          if (active) timer = setTimeout(poll, POLL_MILLISECONDS);
        });
    };
    poll();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [job.id, onFinished]);

  return (
    <div className="job-progress">
      <p>{label}</p>
      {progress === null ? (
        <progress max={100} aria-label={label} />
      ) : (
        <>
          <progress max={100} value={progress} aria-label={label} />
          <span> {progress}%</span>
        </>
      )}
    </div>
  );
}
