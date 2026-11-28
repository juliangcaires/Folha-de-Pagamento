import { http } from "./http";

export type TipoIntegracao = "ESOCIAL" | "DCTFWEB" | "FGTS_DIGITAL" | "PONTO" | "FINANCEIRO" | "CONTABIL" | "BANCARIO";
export interface Integracao {
  id_integracao: number; id_competencia: number; tipo: TipoIntegracao; rotulo: string; data_hora: string; status: "ACEITO" | "REJEITADO" | "FALHA";
  protocolo: string | null; mensagem: string | null; usuario: string | null;
}
export interface CertificadoStatus { existe: boolean; valido: boolean; tipo?: string; validade?: string; dias_restantes?: number; nome_arquivo?: string; mensagem: string; empresa?: string | null }
export interface StatusIntegracoes {
  competencia: string; status_competencia: "ABERTA" | "FECHADA"; trabalhadores: number; certificado: CertificadoStatus;
  integracoes: Record<TipoIntegracao, { rotulo: string; aceito: boolean; tentativas: number; ultimo: Integracao | null }>;
  remessa: { id_remessa: number; padrao: string; valor_total: number; data_pagamento: string | null } | null;
}
export interface RespostaEnvio extends Integracao { resumo?: Record<string, unknown> | null; assinatura?: string; reenvio_liberado: boolean; dados?: Record<string, unknown>; lancamentos?: Lancamento[]; totais?: { debitos: number; creditos: number; balanceado: boolean } }
export interface Lancamento { conta: string; historico: string; tipo: "D" | "C"; valor: number }
export interface ResumoPonto { linhas_lidas: number; eventos_criados: number; duplicados_ignorados: number; inconsistencias: { linha: number; mensagem: string }[] }
export interface PreviaFinanceiro {
  liquido_total: number; encargos: Record<string, number>; total_encargos: number; beneficios: number; total_a_pagar: number; trabalhadores: number;
}
export interface PreviaContabil { lancamentos: Lancamento[]; pendencias: { codigo: string; rubrica: string }[]; totais: { debitos: number; creditos: number; balanceado: boolean } }
export interface InfoRemessa {
  remessa: { id_remessa: number; padrao: string; valor_total: number; data_pagamento: string | null } | null;
  sem_dados_bancarios: Record<"CNAB" | "PIX", { id_colaborador: number; nome: string }[]>;
}
export interface CertificadoLinha {
  id_certificado: number; id_empresa: number; empresa: string | null; tipo: "A1" | "A3"; nome_arquivo: string | null; validade: string;
  situacao: "VIGENTE" | "SUBSTITUIDO"; valido: boolean; dias_restantes: number;
}

type Q = Record<string, string | number | boolean | undefined>;
const S = "integracao" as const;
export const integracaoApi = {
  status: (id: number) => http.get<StatusIntegracoes>(S, `/competencias/${id}/status`),
  historico: (id: number, tipo?: string) => http.get<Integracao[]>(S, `/competencias/${id}/integracoes`, { tipo }),
  transmitir: (id: number, tipo: "esocial" | "dctfweb" | "fgts", simular: boolean) => http.post<RespostaEnvio>(S, `/competencias/${id}/transmitir/${tipo}`, undefined, { simular_falha: simular }),
  previaFinanceiro: (id: number) => http.get<PreviaFinanceiro>(S, `/competencias/${id}/financeiro/previa`),
  financeiro: (id: number, simular: boolean) => http.post<RespostaEnvio>(S, `/competencias/${id}/financeiro`, undefined, { simular_falha: simular }),
  previaContabil: (id: number) => http.get<PreviaContabil>(S, `/competencias/${id}/contabil/previa`),
  contabil: (id: number, simular: boolean) => http.post<RespostaEnvio>(S, `/competencias/${id}/contabil`, undefined, { simular_falha: simular }),
  pontoCsv: (id: number, form: FormData, simular: boolean) => http.upload<RespostaEnvio & { resumo: ResumoPonto | null }>(S, `/competencias/${id}/ponto/csv`, form, { simular_falha: simular }),
  pontoBuscar: (id: number, simular: boolean) => http.post<RespostaEnvio & { resumo: ResumoPonto | null }>(S, `/competencias/${id}/ponto/buscar`, undefined, { simular_falha: simular }),
  remessa: (id: number) => http.get<InfoRemessa>(S, `/competencias/${id}/remessa`),
  gerarRemessa: (id: number, d: { padrao: string; excluir_sem_dados: boolean }, simular: boolean) =>
    http.post<RespostaEnvio & { pagamentos?: number; excluidos?: { nome: string }[]; remessa: { valor_total: number } | null }>(S, `/competencias/${id}/remessa`, d, { simular_falha: simular }),
  certificadoStatus: (idEmpresa: number) => http.get<CertificadoStatus>(S, "/certificado/status", { id_empresa: idEmpresa }),
  certificados: (p: Q = {}) => http.get<CertificadoLinha[]>(S, "/certificados", p),
  empresas: () => http.get<{ id_empresa: number; nome_empresa: string }[]>(S, "/empresas"),
  cadastrarCertificado: (form: FormData) => http.upload<CertificadoLinha>(S, "/certificados", form),
};
