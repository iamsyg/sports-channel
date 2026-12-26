export interface MatchSummary {
  id: string;
  is_demo: boolean;
  title: string;
  team_a: string;
  team_b: string;
  status: 'scheduled' | 'live' | 'completed';
  overs_per_innings: number;
  current_innings_number: number | null;
  is_paused: boolean;
}
