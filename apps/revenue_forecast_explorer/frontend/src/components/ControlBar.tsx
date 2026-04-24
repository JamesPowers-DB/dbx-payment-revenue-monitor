interface Props {
  segment: string;
  onSegmentChange: (s: string) => void;
  showMacro: boolean;
  onMacroToggle: (v: boolean) => void;
  scenarioPct: number;
  onScenarioChange: (pct: number) => void;
  segments: string[];
}

export default function ControlBar({
  segment,
  onSegmentChange,
  showMacro,
  onMacroToggle,
  scenarioPct,
  onScenarioChange,
  segments,
}: Props) {
  const options = ["all", ...segments];
  return (
    <div className="control-bar">
      <div className="control-group">
        <span className="lbl">Segment</span>
        {options.map((s) => (
          <button
            key={s}
            className={`filter-pill ${segment === s ? "active" : ""}`}
            onClick={() => onSegmentChange(s)}
          >
            {s}
          </button>
        ))}
      </div>

      <div className="control-group" style={{ marginLeft: "auto" }}>
        <label className="toggle">
          <input
            type="checkbox"
            checked={showMacro}
            onChange={(e) => onMacroToggle(e.target.checked)}
          />
          <span>Macro overlay</span>
        </label>
      </div>

      <div className="control-group">
        <span className="lbl">Scenario</span>
        <input
          className="scenario-slider"
          type="range"
          min={-5}
          max={5}
          step={0.5}
          value={scenarioPct}
          onChange={(e) => onScenarioChange(Number(e.target.value))}
        />
        <span className="scenario-value">
          {scenarioPct > 0 ? "+" : ""}
          {scenarioPct.toFixed(1)}%
        </span>
      </div>
    </div>
  );
}
