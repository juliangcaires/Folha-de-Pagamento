/** Cliente HTTP único: anexa o JWT, normaliza os erros da API ({erro, mensagem, campos}) e faz downloads. */

export type Servico = "auth" | "cadastro" | "folha" | "portal" | "documentos" | "integracao" | "auditoria";

const CHAVE_TOKEN = "nexo_token";

export const tokenStore = {
  ler: (): string | null => {
    try { return localStorage.getItem(CHAVE_TOKEN); } catch { return null; }
  },
  gravar: (t: string) => { try { localStorage.setItem(CHAVE_TOKEN, t); } catch { /* sem armazenamento */ } },
  limpar: () => { try { localStorage.removeItem(CHAVE_TOKEN); } catch { /* sem armazenamento */ } },
};

export class ApiError extends Error {
  status: number;
  erro: string;
  campos: Record<string, string>;
  detalhes?: unknown;
  constructor(status: number, erro: string, mensagem: string, campos: Record<string, string> = {}, detalhes?: unknown) {
    super(mensagem);
    this.status = status;
    this.erro = erro;
    this.campos = campos;
    this.detalhes = detalhes;
  }
}

type Params = Record<string, string | number | boolean | null | undefined>;

interface Opcoes {
  metodo?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  params?: Params;
  corpo?: unknown;
  form?: FormData;
  semAuth?: boolean;
}

function montarUrl(servico: Servico, caminho: string, params?: Params): string {
  const qs = new URLSearchParams();
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
  });
  const q = qs.toString();
  return `/api/${servico}${caminho}${q ? `?${q}` : ""}`;
}

async function lerErro(r: Response): Promise<ApiError> {
  let corpo: { erro?: string; mensagem?: string; campos?: Record<string, string>; detalhes?: unknown } = {};
  try { corpo = await r.json(); } catch { /* corpo vazio */ }
  const padrao = r.status === 0 || r.status >= 502
    ? "Não foi possível falar com o servidor. Verifique se os serviços estão em execução."
    : "Ocorreu um erro inesperado.";
  return new ApiError(r.status, corpo.erro ?? "erro", corpo.mensagem ?? padrao, corpo.campos ?? {}, corpo.detalhes);
}

async function enviar(servico: Servico, caminho: string, o: Opcoes = {}): Promise<Response> {
  const cab: Record<string, string> = {};
  const token = tokenStore.ler();
  if (token && !o.semAuth) cab.Authorization = `Bearer ${token}`;
  let corpo: BodyInit | undefined;
  if (o.form) corpo = o.form;
  else if (o.corpo !== undefined) { cab["Content-Type"] = "application/json"; corpo = JSON.stringify(o.corpo); }
  let r: Response;
  try {
    r = await fetch(montarUrl(servico, caminho, o.params), { method: o.metodo ?? "GET", headers: cab, body: corpo });
  } catch {
    throw new ApiError(0, "rede", "Não foi possível falar com o servidor. Verifique se os serviços estão em execução.");
  }
  if (!r.ok) {
    const e = await lerErro(r);
    if (r.status === 401 && !o.semAuth) window.dispatchEvent(new CustomEvent("nexo:sessao-expirada"));
    throw e;
  }
  return r;
}

async function json<T>(servico: Servico, caminho: string, o: Opcoes = {}): Promise<T> {
  const r = await enviar(servico, caminho, o);
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}

export const http = {
  get: <T>(s: Servico, c: string, params?: Params) => json<T>(s, c, { params }),
  post: <T>(s: Servico, c: string, corpo?: unknown, params?: Params) => json<T>(s, c, { metodo: "POST", corpo, params }),
  put: <T>(s: Servico, c: string, corpo?: unknown) => json<T>(s, c, { metodo: "PUT", corpo }),
  patch: <T>(s: Servico, c: string, corpo?: unknown) => json<T>(s, c, { metodo: "PATCH", corpo }),
  delete: <T>(s: Servico, c: string) => json<T>(s, c, { metodo: "DELETE" }),
  upload: <T>(s: Servico, c: string, form: FormData, params?: Params) => json<T>(s, c, { metodo: "POST", form, params }),
  login: <T>(corpo: unknown) => json<T>("auth", "/login", { metodo: "POST", corpo, semAuth: true }),
};

/** Baixa um arquivo (PDF, XLSX, CSV...) respeitando o JWT e dispara o download no navegador. */
export async function baixar(servico: Servico, caminho: string, nomePadrao: string, params?: Params): Promise<void> {
  const r = await enviar(servico, caminho, { params });
  const cd = r.headers.get("content-disposition") ?? "";
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd);
  const nome = m ? decodeURIComponent(m[1]) : nomePadrao;
  const blob = await r.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Abre um arquivo (ex.: PDF) em nova aba, com o JWT. */
export async function abrirArquivo(servico: Servico, caminho: string, params?: Params): Promise<void> {
  const r = await enviar(servico, caminho, { params });
  const url = URL.createObjectURL(await r.blob());
  window.open(url, "_blank");
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

export interface Pagina<T> { itens: T[]; pagina: number; tamanho: number; total: number; paginas: number }
