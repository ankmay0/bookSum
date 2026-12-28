interface Props {
  done: number;
  total: number;
}

export function ProgressBar({ done, total }: Props) {
  return (
    <div
      className="bar"
      role="progressbar"
      aria-label="Cards read"
      aria-valuenow={done}
      aria-valuemax={total}
    >
      <i style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
    </div>
  );
}
