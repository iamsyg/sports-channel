export interface AskMatchFact {
  key: string;
  label: string;
  value: number | string | null;
}

export interface AskMatchDataResponse {
  supported: boolean;
  intent: string | null;
  facts: AskMatchFact[];
  reason: string | null;
}
