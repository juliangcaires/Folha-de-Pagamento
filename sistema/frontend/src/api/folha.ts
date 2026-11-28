import { http, Pagina } from "./http";

export interface CompetenciaResumo {
  id_competencia: number; id_empresa: number; empresa: string; mes_ano: string; status: "ABERTA" | "FECHADA";
  data_fechamento: string | null; responsavel: string | null;
}
export interface CompetenciaDetalhe extends CompetenciaResumo {
  eventos: { total: number; aprovados: number; pendentes: number; revisar: number };
  calculada: boolean; data_calculo: string | null; holerites: number; total_liquido: number; total_proventos: number; inconsistencias: number;
  etapas: { numero: number; nome: string; situacao: string }[];
}
export type StatusEvento = "PENDENTE" | "APROVADO" | "REVISAR";
export interface Evento {
  id_evento: number; id_colaborador: number; id_competencia: number; id_rubrica: number; data_evento: string; quantidade: number | null; valor: number | null;
  status: StatusEvento; observacao: string | null; origem: "MANUAL" | "PONTO"; colaborador: string; matricula: string | null; rubrica_codigo: string;
  rubrica: string; natureza: string; valor_calculado: number | null;
}
export interface OpcoesCompetencia {
  colaboradores: { id_colaborador: number; nome: string; matricula: string | null }[];
  rubricas: { id_rubrica: number; codigo: string; nome: string; natureza: string }[]; mes: number; ano: number;
}
export interface ItemHolerite {
  codigo: string; id_rubrica: number; nome: string; natureza: string; referencia: number | null; unidade: string | null; valor: number;
  provento: number | null; desconto: number | null; formula: string; nota: string | null;
}
export interface HoleriteLinha {
  id_holerite: number; id_colaborador: number; nome: string; matricula: string | null; cargo: string; total_proventos: number; total_descontos: number;
  valor_inss: number; valor_irrf: number; valor_fgts: number; valor_liquido: number; data_calculo: string;
}
export interface HoleriteDetalhe {
  id_colaborador: number; total_proventos: number; total_descontos: number; base_inss: number; valor_inss: number; base_irrf: number; valor_irrf: number;
  base_fgts: number; valor_fgts: number; valor_liquido: number; data_calculo?: string; itens: ItemHolerite[]; competencia: string;
  colaborador: { nome: string; matricula: string | null; cargo?: string; jornada?: string | null; salario?: number };
  dias_trabalhados?: number; inconsistencias?: string[];
}
export interface ResumoCalculo {
  colaboradores: number; total_proventos: number; total_descontos: number; total_liquido: number; total_inss: number; total_irrf: number; total_fgts: number;
  inconsistencias: { colaborador: string; id_colaborador: number; mensagem: string }[];
}
export interface ResultadoSimulado extends HoleriteDetalhe {
  nome: string; oficial: { valor_liquido: number; total_proventos: number; total_descontos: number } | null; variacao_liquido: number | null;
}
export interface Simulacao {
  simulacao: true; mensagem: string; resumo: ResumoCalculo; oficial: { total_proventos: number; total_descontos: number; total_liquido: number } | null;
  resultados: ResultadoSimulado[];
}
export interface ItemValidacao { tipo: string; severidade: "IMPEDITIVA" | "ALERTA"; colaborador: string | null; mensagem: string }
export interface Validacao { competencia: string; status: string; itens: ItemValidacao[]; impeditivas: number; alertas: number; pode_fechar: boolean }
export interface Dashboard {
  competencia: CompetenciaResumo; calculada: boolean; valor_total_folha: number | null; valor_liquido: number | null; colaboradores_ativos: number;
  aprovacoes_pendentes: { total: number; lancamentos: number; solicitacoes: number };
  alertas_validacao: { total: number; impeditivas: number };
  variacao: { mes_ano: string; percentual: number } | null; evolucao: { mes_ano: string; proventos: number; liquido: number }[];
}
export interface MeuHolerite { id_competencia: number; mes_ano: string; data_fechamento: string | null; total_proventos: number; total_descontos: number; valor_liquido: number }

type P = Record<string, string | number | boolean | undefined>;
export const folhaApi = {
  competencias: () => http.get<CompetenciaResumo[]>("folha", "/competencias"),
  abrir: (d: { id_empresa: number; mes_ano: string }) => http.post<CompetenciaResumo>("folha", "/competencias", d),
  detalhe: (id: number) => http.get<CompetenciaDetalhe>("folha", `/competencias/${id}`),
  opcoes: (id: number) => http.get<OpcoesCompetencia>("folha", `/competencias/${id}/opcoes`),
  dashboard: (id: number) => http.get<Dashboard>("folha", "/dashboard", { id_competencia: id }),
  eventos: (id: number, p: P = {}) => http.get<Pagina<Evento>>("folha", `/competencias/${id}/eventos`, p),
  criarEvento: (id: number, d: unknown) => http.post<Evento>("folha", `/competencias/${id}/eventos`, d),
  alterarEvento: (id: number, ev: number, d: unknown) => http.put<Evento>("folha", `/competencias/${id}/eventos/${ev}`, d),
  statusEvento: (id: number, ev: number, status: StatusEvento, observacao?: string | null) => http.post<Evento>("folha", `/competencias/${id}/eventos/${ev}/status`, { status, observacao }),
  excluirEvento: (id: number, ev: number) => http.delete<unknown>("folha", `/competencias/${id}/eventos/${ev}`),
  aprovarPendentes: (id: number) => http.post<{ aprovados: number }>("folha", `/competencias/${id}/eventos/aprovar-pendentes`),
  calcular: (id: number) => http.post<{ resumo: ResumoCalculo; holerites: HoleriteLinha[] }>("folha", `/competencias/${id}/calcular`),
  simular: (id: number, d: unknown) => http.post<Simulacao>("folha", `/competencias/${id}/simular`, d),
  holerites: (id: number) => http.get<HoleriteLinha[]>("folha", `/competencias/${id}/holerites`),
  holerite: (id: number, colab: number) => http.get<HoleriteDetalhe>("folha", `/competencias/${id}/holerites/${colab}`),
  validacao: (id: number) => http.get<Validacao>("folha", `/competencias/${id}/validacao`),
  fechar: (id: number) => http.post<CompetenciaResumo>("folha", `/competencias/${id}/fechar`),
  meusHolerites: () => http.get<MeuHolerite[]>("folha", "/meus-holerites"),
  meuHolerite: (id: number) => http.get<HoleriteDetalhe>("folha", `/meus-holerites/${id}`),
};
