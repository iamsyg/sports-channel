export interface ChatMessageCreate {
  text: string;
}

export interface ChatMessage {
  id: string;
  match_id: string;
  user_id: string;
  sender_name: string;
  text: string;
  created_at: string;
}
