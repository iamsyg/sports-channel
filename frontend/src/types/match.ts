export interface MatchSummary {
  id: string;
  title: string;
  team_a: string;
  team_b: string;
  status: 'scheduled' | 'live' | 'completed';
  overs_per_innings: number;
  current_innings_number: number | null;
}
