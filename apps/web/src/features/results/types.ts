import type { components } from "@/lib/api-types";

type Schemas = components["schemas"];

export type Player = Schemas["PlayerOut"];
export type PlayerRef = Schemas["PlayerRefOut"];
export type Tournament = Schemas["TournamentOut"];
export type TournamentIn = Schemas["TournamentIn"];
export type TournamentDetail = Schemas["TournamentDetailOut"];
export type Match = Schemas["MatchOut"];
export type MatchIn = Schemas["MatchIn"];
export type MatchRecord = Schemas["RecordOut"];
export type PlayerStats = Schemas["PlayerStatsOut"];
export type Pairs = Schemas["PairsOut"];
export type Leaderboard = Schemas["LeaderboardOut"];
export type CourtSide = Schemas["CourtSide"];
export type Team = Schemas["Team"];

export const SIDE_LABEL: Record<CourtSide, string> = { left: "lewa", right: "prawa" };

export function sideLabel(side: CourtSide | null | undefined): string {
  return side ? SIDE_LABEL[side] : "nieznana";
}
