interface Props {
  asOf?: string | null;
}

export default function Header({ asOf }: Props) {
  return (
    <header className="app-header">
      <div>
        <h1>Retention Command Center</h1>
        <div className="sub">NCR Voyix · Payments Division</div>
      </div>
      <div className="meta">
        {asOf ? `SCORED ${asOf}` : "SCORED —"}
      </div>
    </header>
  );
}
