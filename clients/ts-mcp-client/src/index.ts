export {
  IndustrialKgClient,
  IndustrialKgApiError,
} from "./client.js";

export type {
  AgentCard,
  AgentSkill,
  AssetLineageResponse,
  AudienceTier,
  CausalDiagnoseRequest,
  CausalDiagnoseResponse,
  FetchLike,
  GraphRAGRequest,
  GraphRAGResponse,
  HealthResponse,
  IndustrialKgClientConfig,
  NL2QueryRequest,
  NL2QueryResponse,
  PartnerExportRequest,
  PartnerExportResponse,
} from "./client.js";

import { IndustrialKgClient } from "./client.js";

async function main(): Promise<void> {
  const baseUrl = process.env.INDUSTRIAL_KG_API_URL ?? "http://localhost:8000";
  const token = process.env.INDUSTRIAL_KG_JWT;
  const client = new IndustrialKgClient({ baseUrl, token });
  const health = await client.getHealth();
  console.log(JSON.stringify(health, null, 2));
}

if (require.main === module) {
  main().catch((err: unknown) => {
    console.error(err instanceof Error ? err.message : String(err));
    process.exit(1);
  });
}