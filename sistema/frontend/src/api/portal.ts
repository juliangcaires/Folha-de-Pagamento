import { http, Pagina } from "./http";

export interface SaldoFerias {
  direito: boolean; motivo: string | null; saldo_dias: number; dias_aprovados: number; dias_pendentes: number; fracoes_usadas: number;
  periodos_completos: number; abono_dias: number; periodo: { inicio: string; fim: string; concessivo_ate: string } | null;
}
export interface Solicitacao {
  id_solicitacao: number; id_colaborador: number; tipo: "FERIAS" | "ATESTADO"; data_solicitacao: string; data_inicio: string; data_fim: string;
  abono_pecuniario: boolean; arquivo: string | null; observacao: string | null; status: "PENDENTE" | "APROVADA" | "REPROVADA";
  id_usuario_analise: number | null; data_analise: string | null; dias: number; tem_anexo: boolean;
  colaborador?: string; matricula?: string | null; cargo?: string; analista?: string | null; tipo_rotulo?: string;
  conflitos?: { tipo: string; data_inicio: string; data_fim: string | null }[];
}
export interface ResumoPortal {
  colaborador: { nome: string; primeiro_nome: string };
  ultimo_holerite: { id_competencia: number; mes_ano: string; valor_liquido: number; total_proventos: number; total_descontos: number } | null;
  ferias: SaldoFerias; solicitacoes_recentes: Solicitacao[];
}
export interface MeusDados {
  nome_completo: string; cpf: string; rg: string | null; data_nascimento: string | null; email: string | null; telefone: string | null; endereco: string | null;
  matricula: string | null; cargo: string; departamento: string | null; empresa: string; data_admissao: string; jornada_trabalho: string | null; situacao: string;
}

export const portalApi = {
  meusDados: () => http.get<MeusDados>("portal", "/meus-dados"),
  resumo: () => http.get<ResumoPortal>("portal", "/resumo"),
  minhasFerias: () => http.get<{ saldo: SaldoFerias; solicitacoes: Solicitacao[] }>("portal", "/minhas-ferias"),
  solicitarFerias: (d: { data_inicio: string; data_fim: string; abono_pecuniario: boolean }) => http.post<Solicitacao>("portal", "/minhas-ferias", d),
  meusAtestados: () => http.get<Solicitacao[]>("portal", "/meus-atestados"),
  enviarAtestado: (form: FormData) => http.upload<Solicitacao>("portal", "/meus-atestados", form),
  solicitacoes: (p: Record<string, string | number | undefined>) => http.get<Pagina<Solicitacao>>("portal", "/solicitacoes", p),
  solicitacao: (id: number) => http.get<Solicitacao>("portal", `/solicitacoes/${id}`),
  analisar: (id: number, d: { decisao: "APROVAR" | "REPROVAR"; observacao?: string | null }) =>
    http.post<Solicitacao & { afastamento_criado: boolean }>("portal", `/solicitacoes/${id}/analisar`, d),
};
