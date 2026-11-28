import { http } from "./http";

export interface Guia { id_guia: number; id_competencia: number; tipo: "INSS" | "FGTS" | "IRRF"; valor: number; vencimento: string; descricao: string }
export interface ColabDoc { id_colaborador: number; nome: string; matricula: string | null; situacao: string; tem_ferias: boolean }
export interface ColunaRel { chave: string; titulo: string; tipo: "texto" | "dinheiro" | "inteiro" }
export interface Relatorio {
  id_relatorio: number | null; tipo: string; titulo: string; competencia: string; empresa: string; vazio: boolean; mensagem?: string;
  colunas: ColunaRel[]; linhas: Record<string, string | number | null>[]; totais: Record<string, number> | null;
}
export interface RelatorioHistorico { id_relatorio: number; tipo: string; titulo: string; periodo: string | null; formato_exportacao: string | null }
export interface TiposRelatorio {
  tipos: { valor: string; rotulo: string }[]; formatos: string[]; departamentos: string[]; cargos: { id_cargo: number; nome_cargo: string }[];
}

export const documentosApi = {
  colaboradores: (idCompetencia: number) => http.get<ColabDoc[]>("documentos", `/competencias/${idCompetencia}/colaboradores`),
  guias: (idCompetencia: number) => http.get<Guia[]>("documentos", "/guias", { id_competencia: idCompetencia }),
  gerarGuia: (idCompetencia: number, tipo: string) => http.post<Guia>("documentos", "/guias", { id_competencia: idCompetencia, tipo }),
  tiposRelatorio: () => http.get<TiposRelatorio>("documentos", "/relatorios/tipos"),
  historico: (idCompetencia: number) => http.get<RelatorioHistorico[]>("documentos", "/relatorios", { id_competencia: idCompetencia }),
  gerarRelatorio: (d: { id_competencia: number; tipo: string; id_cargo?: number | null; departamento?: string | null }) => http.post<Relatorio>("documentos", "/relatorios", d),
};
