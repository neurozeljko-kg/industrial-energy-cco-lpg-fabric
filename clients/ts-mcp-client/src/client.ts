/**
 * Strongly typed client for the Industrial Energy & C-RME Knowledge Fabric REST/A2A API.
 * Uses native Node 20+/22 fetch with zero external runtime dependencies.
 */

export type AudienceTier = "PUBLIC" | "PARTNER";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  nodes: number;
  relationships: number;
}

export interface AgentSkill {
  id: string;
  name: string;
  description: string;
  endpoint: string;
  requiredRoles: string[];
}

export interface AgentCard {
  name: string;
  description: string;
  url: string;
  version: string;
  protocolVersion: string;
  skills: AgentSkill[];
}

export interface AssetLineageResponse {
  asset: Record<string, unknown>;
  site: Record<string, unknown> | null;
  components: Record<string, unknown>[];
  suppliers: Record<string, unknown>[];
  sensors: Record<string, unknown>[];
  fault_events: Record<string, unknown>[];
  caller_role: string;
}

export interface CausalDiagnoseRequest {
  target_fault_id: string;
  mitigated_fault_ids: string[];
}

export interface CausalDiagnoseResponse {
  "@id": string;
  "@type": string[];
  "prov:generatedAtTime": string;
  "prov:wasGeneratedBy": Record<string, unknown>;
  summary: string;
  root_cause_trace: {
    target_fault_id: string;
    baseline_probability: number;
    root_causes: string[];
    causal_chain_count: number;
  };
  counterfactual_analysis: {
    do_intervention: string[];
    post_intervention_target_probability: number;
    relative_risk_reduction_pct: number;
    estimated_cost_usd: number;
  };
}

export interface PartnerExportRequest {
  audience: AudienceTier;
  pseudonymize_suppliers?: boolean;
}

export interface PartnerExportResponse {
  requested_by: string;
  export: {
    audience_tier: string;
    node_count: number;
    relationship_count: number;
    redacted_node_count: number;
    zero_leak_audit: {
      passed: boolean;
      leak_count: number;
      leaks: string[];
    };
  };
}

export interface NL2QueryRequest {
  question: string;
  execute_sparql?: boolean;
}

export interface NL2QueryResponse {
  question: string;
  matched_intent: string;
  read_only_verified: boolean;
  queries: {
    sparql: string;
    cypher: string;
    sql: string;
  };
  sparql_row_count: number;
  sparql_rows: Record<string, string>[];
}

export interface GraphRAGRequest {
  question: string;
  top_k?: number;
  max_hops?: number;
}

export interface GraphRAGResponse {
  question: string;
  qdrant_mode: string;
  vector_dim: number;
  vector_hits: Array<{
    chunk_id: string;
    doc_id: string;
    asset_id: string;
    score: number;
    excerpt: string;
  }>;
  graph_context: {
    seed_assets: string[];
    expanded_node_count: number;
    entities_by_label: Record<string, string[]>;
  };
}

export type FetchLike = (
  input: string | URL,
  init?: RequestInit
) => Promise<Response>;

export interface IndustrialKgClientConfig {
  baseUrl: string;
  token?: string;
  fetchImpl?: FetchLike;
}

export class IndustrialKgApiError extends Error {
  public readonly status: number;
  public readonly detail: string;

  constructor(status: number, detail: string) {
    super(`Industrial KG API error (${status}): ${detail}`);
    this.name = "IndustrialKgApiError";
    this.status = status;
    this.detail = detail;
  }
}

export class IndustrialKgClient {
  private readonly baseUrl: string;
  private readonly token?: string;
  private readonly fetchImpl: FetchLike;

  constructor(config: IndustrialKgClientConfig) {
    this.baseUrl = config.baseUrl.replace(/\/+$/, "");
    this.token = config.token;
    this.fetchImpl = config.fetchImpl ?? globalThis.fetch;
  }

  private async request<T>(
    path: string,
    method: "GET" | "POST",
    body?: unknown
  ): Promise<T> {
    const headers: Record<string, string> = {
      Accept: "application/json",
    };
    if (this.token) {
      headers.Authorization = `Bearer ${this.token}`;
    }
    const init: RequestInit = { method, headers };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }

    const resp = await this.fetchImpl(`${this.baseUrl}${path}`, init);
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        const errJson = (await resp.json()) as { detail?: string };
        if (errJson.detail) {
          detail = errJson.detail;
        }
      } catch {
        // Ignore non-JSON error body
      }
      throw new IndustrialKgApiError(resp.status, detail);
    }
    return (await resp.json()) as T;
  }

  getHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health", "GET");
  }

  getAgentCard(): Promise<AgentCard> {
    return this.request<AgentCard>("/.well-known/agent.json", "GET");
  }

  getAssetLineage(assetId: string): Promise<AssetLineageResponse> {
    const encoded = encodeURIComponent(assetId);
    return this.request<AssetLineageResponse>(
      `/v1/asset-lineage?asset_id=${encoded}`,
      "GET"
    );
  }

  diagnoseCausalFault(
    req: CausalDiagnoseRequest
  ): Promise<CausalDiagnoseResponse> {
    return this.request<CausalDiagnoseResponse>(
      "/v1/causal-diagnose",
      "POST",
      req
    );
  }

  requestPartnerExport(
    req: PartnerExportRequest
  ): Promise<PartnerExportResponse> {
    return this.request<PartnerExportResponse>(
      "/v1/partner-export",
      "POST",
      {
        audience: req.audience,
        pseudonymize_suppliers: req.pseudonymize_suppliers ?? true,
      }
    );
  }

  runNl2Query(req: NL2QueryRequest): Promise<NL2QueryResponse> {
    return this.request<NL2QueryResponse>("/v1/nl2query", "POST", {
      question: req.question,
      execute_sparql: req.execute_sparql ?? true,
    });
  }

  runGraphRag(req: GraphRAGRequest): Promise<GraphRAGResponse> {
    return this.request<GraphRAGResponse>("/v1/graphrag", "POST", {
      question: req.question,
      top_k: req.top_k ?? 3,
      max_hops: req.max_hops ?? 2,
    });
  }
}