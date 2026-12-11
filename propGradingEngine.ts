export const TERMINAL_CODE = "1982";

export type PropMarket = "PTS" | "REB" | "AST" | "3PM" | "PR" | "PA" | "PRA" | "RA";
export type Side = "OVER" | "UNDER";
export type PaletteMode = "PRIMARY" | "CLASSIC"; // PRIMARY: Blue/Orange/Red | CLASSIC: Green/Yellow/Red
export type Verdict = "LOCK" | "LEAN" | "PASS";

export interface MarketLine {
  market: PropMarket;
  line: number;
  overOdds: number;
  underOdds: number;
  book: "DK" | "HRB" | string;
}

export interface PlayerInputs {
  playerId: string;
  name: string;
  team: string;
  opponent: string;
  isStarter: boolean;
  isSpotStarterOrVacuum?: boolean;
  mpg: number;
  fgaPerGame: number;
  usagePct: number;
  pfPerGame: number;
  averages: Partial<Record<PropMarket, {
    l5: number;
    l10: number;
    l20: number;
    season2026: number;
    homeAway: number;
    withoutStar?: number;
  }>>;
  hitRates: Partial<Record<PropMarket, { over: number; under: number }>>;
  opportunityRatio?: Partial<Record<PropMarket, number>>;
  matchupScore?: number;
  gameScriptScore?: number;
}

export interface GradedProp {
  terminalCode: string;
  playerId: string;
  name: string;
  market: PropMarket;
  line: number;
  bestSide: Side;
  bestOdds: number;
  impliedProb: number;
  hookWarning: boolean;
  overScore: number;
  underScore: number;
  verdict: Verdict;
  colorTag: string;
}

export function passesStep0Gate(p: PlayerInputs): boolean {
  const rule0A = p.isStarter;
  const rule0B = p.usagePct >= 22.0 || p.fgaPerGame >= 13.5;
  const rule0C = Boolean(p.isSpotStarterOrVacuum);
  const rule0D = p.mpg >= 26.0;
  return rule0A || rule0B || rule0C || rule0D;
}

export function americanToImpliedProb(odds: number): number {
  return odds < 0 ? Math.abs(odds) / (Math.abs(odds) + 100) : 100 / (odds + 100);
}

export function getColorTag(verdict: Verdict, palette: PaletteMode): string {
  if (verdict === "LOCK") return palette === "PRIMARY" ? "BLUE (LOCK)" : "GREEN (LOCK)";
  if (verdict === "LEAN") return palette === "PRIMARY" ? "ORANGE (LEAN)" : "YELLOW (LEAN)";
  return "RED (PASS)";
}

function scoreSide(
  p: PlayerInputs,
  m: MarketLine,
  side: Side
): { score: number; hookWarning: boolean } {
  const avg = p.averages[m.market];
  const baseVal = avg?.l10 ?? avg?.season2026 ?? m.line;
  const hookWarning = Math.abs(baseVal - m.line) <= 0.5;

  const hr = p.hitRates[m.market]?.[side === "OVER" ? "over" : "under"] ?? 0.5;
  const odds = side === "OVER" ? m.overOdds : m.underOdds;
  const imp = americanToImpliedProb(odds);
  const edgeOverVig = Math.max(0, hr - imp);
  const hookPenalty = hookWarning ? 4 : 0;
  const pts18 = Math.min(30, Math.max(0, Math.round((hr * 22 + edgeOverVig * 80) - hookPenalty)));

  const trendVal = avg?.l5 ?? baseVal;
  const aligned = side === "OVER" ? trendVal > m.line && baseVal > m.line : trendVal < m.line && baseVal < m.line;
  const ptsTrend = aligned ? 16 : hookWarning ? 10 : 6;
  const starBonus = avg?.withoutStar !== undefined ? 4 : 2;
  const pts20 = Math.min(20, ptsTrend + starBonus);

  const foulDrag = p.pfPerGame >= 3.2 ? -5 : p.pfPerGame >= 2.6 ? -2 : 0;
  const scriptBase = (p.gameScriptScore ?? 6) * 2;
  const ptsScript = Math.min(20, Math.max(0, Math.round(scriptBase + foulDrag)));

  const oppRatio = p.opportunityRatio?.[m.market] ?? 1.5;
  const oppPts = oppRatio >= 1.75 ? 10 : oppRatio >= 1.45 ? 7 : 4;
  const matchupPts = Math.min(20, Math.max(0, Math.round((p.matchupScore ?? 6) * 2)));
  const pts30 = Math.min(30, matchupPts + oppPts);

  return {
    score: Math.min(100, pts18 + pts20 + ptsScript + pts30),
    hookWarning,
  };
}

export function gradeTwoWayProp(
  p: PlayerInputs,
  m: MarketLine,
  palette: PaletteMode = "PRIMARY"
): GradedProp {
  const overEval = scoreSide(p, m, "OVER");
  const underEval = scoreSide(p, m, "UNDER");
  const bestSide: Side = overEval.score >= underEval.score ? "OVER" : "UNDER";
  const bestScore = bestSide === "OVER" ? overEval.score : underEval.score;
  const bestOdds = bestSide === "OVER" ? m.overOdds : m.underOdds;

  const verdict: Verdict = bestScore >= 80 ? "LOCK" : bestScore >= 65 ? "LEAN" : "PASS";

  return {
    terminalCode: TERMINAL_CODE,
    playerId: p.playerId,
    name: p.name,
    market: m.market,
    line: m.line,
    bestSide,
    bestOdds,
    impliedProb: Number((americanToImpliedProb(bestOdds) * 100).toFixed(1)),
    hookWarning: bestSide === "OVER" ? overEval.hookWarning : underEval.hookWarning,
    overScore: overEval.score,
    underScore: underEval.score,
    verdict,
    colorTag: getColorTag(verdict, palette),
  };
}

export function computeHalftime2H(params: {
  liveFullGameLine: number;
  firstHalfStat: number;
  firstHalfFouls: number;
  halftimeLeadMargin: number;
  baseSecondHalfMinutes: number;
  perMinuteRate: number;
}) {
  const neededIn2H = Number((params.liveFullGameLine - params.firstHalfStat).toFixed(1));
  let projected2HMinutes = params.baseSecondHalfMinutes;
  const flags: string[] = [];

  if (params.halftimeLeadMargin >= 18) {
    projected2HMinutes = Math.min(projected2HMinutes, 12);
    flags.push("HIGH_2H_BENCH_RISK_18PT_BLOWOUT");
  }
  if (params.firstHalfFouls >= 3) {
    projected2HMinutes = Math.max(4, projected2HMinutes - 4);
    flags.push("FOUL_TROUBLE_OVERRIDE_3PLUS_1H_PF");
  }

  const projected2HOutput = Number((params.perMinuteRate * projected2HMinutes).toFixed(1));

  return {
    terminalCode: TERMINAL_CODE,
    neededIn2H,
    projected2HMinutes,
    projected2HOutput,
    edgeVsNeeded: Number((projected2HOutput - neededIn2H).toFixed(1)),
    flags,
  };
}

export interface SlipLeg {
  playerId: string;
  playerName: string;
  market: PropMarket;
  side: Side;
  highUsage?: boolean;
  isBig?: boolean;
}

export function auditSlipCorrelation(legs: SlipLeg[]) {
  const alerts: { level: "RED" | "ORANGE" | "GOOD"; message: string }[] = [];
  const overlapMap: Record<PropMarket, PropMarket[]> = {
    PTS: ["PRA", "PR", "PA"],
    REB: ["PRA", "PR", "RA"],
    AST: ["PRA", "PA", "RA"],
    "3PM": ["PTS", "PRA"],
    PR: ["PTS", "REB", "PRA"],
    PA: ["PTS", "AST", "PRA"],
    PRA: ["PTS", "REB", "AST", "PR", "PA", "RA"],
    RA: ["REB", "AST", "PRA"],
  };

  for (let i = 0; i < legs.length; i++) {
    for (let j = i + 1; j < legs.length; j++) {
      const a = legs[i];
      const b = legs[j];

      if (a.playerId === b.playerId) {
        if (a.side !== b.side && a.market === b.market) {
          alerts.push({ level: "RED", message: `Opposing sides on ${a.playerName} (${a.market})` });
        } else if (overlapMap[a.market]?.includes(b.market)) {
          alerts.push({ level: "RED", message: `Same-player overlap on ${a.playerName} (${a.market} + ${b.market})` });
        }
      } else {
        if (a.side === "OVER" && b.side === "OVER" && a.highUsage && b.highUsage && a.market === "PTS" && b.market === "PTS") {
          alerts.push({ level: "ORANGE", message: `Usage cannibalization: ${a.playerName} + ${b.playerName} PTS OVER` });
        }
        if (a.side === "OVER" && b.side === "OVER" && a.isBig && b.isBig && a.market === "REB" && b.market === "REB") {
          alerts.push({ level: "ORANGE", message: `Glass cannibalization: ${a.playerName} + ${b.playerName} REB OVER` });
        }
        if (a.side === "OVER" && b.side === "OVER" && a.market === "AST" && (b.market === "PTS" || b.market === "3PM")) {
          alerts.push({ level: "GOOD", message: `Synergy stack: ${a.playerName} AST OVER + ${b.playerName} ${b.market} OVER` });
        }
      }
    }
  }

  return { terminalCode: TERMINAL_CODE, alerts };
}
