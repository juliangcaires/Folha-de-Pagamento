import { http, Pagina } from "./http";

export interface Alteracao { campo: string; rotulo: string; antes: unknown; depois: unknown }
export interface LogLinha { id_log: number; data_hora: string; usuario: string | null; login: string | null; id_usuario: number; ip: string | null; funcionalidade: string; acao: string }
export interface LogDetalhe extends LogLinha { dados_anteriores: unknown; dados_novos: unknown; alteracoes: Alteracao[] }
export interface HistoricoItem extends LogLinha { alteracoes: Alteracao[]; tipo: "INCLUSAO" | "ALTERACAO" }
export interface FiltrosLog { usuarios: { id_usuario: number; nome: string; login: string }[]; funcionalidades: string[] }

type Q = Record<string, string | number | undefined>;
export const auditoriaApi = {
  filtros: () => http.get<FiltrosLog>("auditoria", "/logs/filtros"),
  logs: (p: Q) => http.get<Pagina<LogLinha> & { mensagem: string | null }>("auditoria", "/logs", p),
  log: (id: number) => http.get<LogDetalhe>("auditoria", `/logs/${id}`),
  historico: (idColaborador: number, p: Q = {}) => http.get<Pagina<HistoricoItem>>("auditoria", `/colaboradores/${idColaborador}/historico`, p),
};
