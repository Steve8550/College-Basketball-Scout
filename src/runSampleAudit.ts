import {
  passesStep0Gate,
  gradeTwoWayProp,
  computeHalftime2H,
  auditSlipCorrelation,
  PlayerInputs,
  MarketLine,
  SlipLeg,
} from "./propGradingEngine";

const sampleRoster: PlayerInputs[] = [
  {
    playerId: "ill-stojakovic",
    name: "Andrej Stojakovic",
    team: "Illinois",
    opponent: "Northwestern",
    isStarter: true,
    mpg: 32.5,
    fgaPerGame: 15.8,
    usagePct: 27.4,
    pfPerGame: 1.9,
    averages: {
      PTS: { l5: 24.2, l10: 23.5, l20: 23.1, season2026: 23.5, homeAway: 24.0 },
      REB: { l5: 5.2, l10: 5.4, l20: 5.3, season2026: 5.4, homeAway: 5.5 },
      AST: { l5: 3.6, l10: 3.4, l20: 3.3, season2026: 3.4, homeAway: 3.5 },
      "3PM": { l5: 2.8, l10: 2.6, l20: 2.5, season2026: 2.6, homeAway: 2.7 },
      PRA: { l5: 33.0, l10: 32.3, l20: 31.7, season2026: 32.3, homeAway: 33.0 },
    },
    hitRates: {
      PTS: { over: 0.70, under: 0.30 },
      REB: { over: 0.50, under: 0.50 },
      AST: { over: 0.60, under: 0.40 },
      "3PM": { over: 0.65, under: 0.35 },
      PRA: { over: 0.68, under: 0.32 },
    },
    opportunityRatio: { PTS: 1.8, REB: 1.4, AST: 1.6, "3PM": 1.8, PRA: 1.75 },
    matchupScore: 8.0,
    gameScriptScore: 8.5,
  },
  {
    playerId: "ill-coleman",
    name: "Quentin Coleman",
    team: "Illinois",
    opponent: "Northwestern",
    isStarter: true,
    mpg: 31.0,
    fgaPerGame: 14.1,
    usagePct: 24.8,
    pfPerGame: 2.1,
    averages: {
      PTS: { l5: 20.6, l10: 20.0, l20: 19.8, season2026: 20.0, homeAway: 20.4 },
      REB: { l5: 6.8, l10: 6.6, l20: 6.5, season2026: 6.6, homeAway: 6.7 },
      AST: { l5: 5.0, l10: 4.7, l20: 4.6, season2026: 4.7, homeAway: 4.9 },
      RA: { l5: 11.8, l10: 11.3, l20: 11.1, season2026: 11.3, homeAway: 11.6 },
    },
    hitRates: {
      PTS: { over: 0.65, under: 0.35 },
      REB: { over: 0.62, under: 0.38 },
      AST: { over: 0.66, under: 0.34 },
      RA: { over: 0.68, under: 0.32 },
    },
    opportunityRatio: { PTS: 1.7, REB: 1.75, AST: 1.8, RA: 1.8 },
    matchupScore: 7.8,
    gameScriptScore: 8.0,
  },
];

const sampleLines: Record<string, MarketLine[]> = {
  "ill-stojakovic": [
    { market: "PTS", line: 21.5, overOdds: -115, underOdds: -105, book: "DK" },
    { market: "REB", line: 5.5, overOdds: -110, underOdds: -110, book: "HRB" },
  ],
  "ill-coleman": [
    { market: "AST", line: 4.5, overOdds: -110, underOdds: -110, book: "DK" },
  ],
};

console.log("=== STEP 0 ELIGIBILITY GATE ===");
const eligible = sampleRoster.filter((p) => passesStep0Gate(p));
console.log(eligible.map((p) => p.name));

console.log("=== TWO-WAY PROP GRADES (#18 & #33) ===");
for (const player of eligible) {
  for (const m of sampleLines[player.playerId] ?? []) {
    console.log(gradeTwoWayProp(player, m, "PRIMARY"));
  }
}

console.log("=== HALFTIME / LIVE 2H CHECK ===");
console.log(
  computeHalftime2H({
    liveFullGameLine: 22.5,
    firstHalfStat: 12,
    firstHalfFouls: 1,
    halftimeLeadMargin: 9,
    baseSecondHalfMinutes: 16.5,
    perMinuteRate: 23.5 / 32.5,
  })
);

console.log("=== PARLAY CORRELATION CHECK ===");
console.log(
  auditSlipCorrelation([
    { playerId: "ill-coleman", playerName: "Quentin Coleman", market: "AST", side: "OVER", highUsage: true },
    { playerId: "ill-stojakovic", playerName: "Andrej Stojakovic", market: "PTS", side: "OVER", highUsage: true },
    { playerId: "ill-stojakovic", playerName: "Andrej Stojakovic", market: "PRA", side: "OVER", highUsage: true },
  ] as SlipLeg[])
);
