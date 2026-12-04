type HealthBarProps = {
  apiLabel: string;
  apiOk: boolean;
  databaseLabel: string;
  databaseOk: boolean;
};

export function HealthBar({ apiLabel, apiOk, databaseLabel, databaseOk }: HealthBarProps) {
  return (
    <div className="health">
      <span className={apiOk ? "pill is-ok" : "pill is-bad"}>{apiLabel}</span>
      <span className={databaseOk ? "pill is-ok" : "pill is-bad"}>{databaseLabel}</span>
    </div>
  );
}
