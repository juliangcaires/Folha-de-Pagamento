import { http, Pagina } from "./http";

type P = Record<string, string | number | boolean | undefined>;

export interface Empresa { id_empresa: number; cnpj: string; nome_empresa: string; categoria: string | null; ativo: boolean; rubricas_copiadas?: number }
export interface Cargo { id_cargo: number; codigo: string; nome_cargo: string; departamento: string | null; faixa_salarial: number | null; ativo: boolean; colaboradores?: number }
export interface Convencao {
  id_cct: number; sindicato: string; vigencia_inicio: string; vigencia_fim: string; data_base: string | null; piso_salarial: number | null;
  regras_jornada: string | null; perc_reajuste: number | null; ativo: boolean;
}
export interface Rubrica {
  id_rubrica: number; id_empresa: number; empresa?: string; codigo: string; nome_rubrica: string; natureza: "PROVENTO" | "DESCONTO" | "INFORMATIVA";
  regra_calculo: string | null; incide_inss: boolean; incide_irrf: boolean; incide_fgts: boolean; conta_contabil: string | null; ativa: boolean;
}
export interface Beneficio { id_beneficio: number; nome: string; tipo: string; forma_calculo: "VALOR" | "PERCENTUAL"; valor: number; ativo: boolean; vinculos_abertos?: number }
export interface TabelaLegal {
  id_tabela: number; tipo: "INSS" | "IRRF"; vigencia_inicio: string; vigencia_fim: string | null; faixa_inicial: number; faixa_final: number | null;
  aliquota: number; deducao: number;
}
export interface Opcoes {
  empresas: Empresa[]; cargos: Cargo[]; convencoes: Convencao[]; beneficios: Beneficio[]; categorias: string[];
  tipos_afastamento: { valor: string; rotulo: string }[];
}

export type Situacao = "ATIVO" | "INATIVO" | "DESLIGADO";
export interface ColaboradorLinha {
  id_colaborador: number; matricula: string | null; nome_completo: string; cpf: string; cargo: string; departamento: string | null;
  empresa: string; id_empresa: number; data_admissao: string; data_demissao: string | null; salario: number; situacao: Situacao;
}
export interface Colaborador {
  id_colaborador: number; id_empresa: number; id_cargo: number; id_cct: number; matricula: string | null; cpf: string; nome_completo: string;
  rg: string | null; data_nascimento: string | null; endereco: string | null; telefone: string | null; email: string | null; data_admissao: string;
  salario: number; jornada_trabalho: string | null; banco: string | null; agencia: string | null; conta: string | null; chave_pix: string | null;
  situacao: Situacao; data_demissao: string | null; motivo_demissao: string | null;
  cargo: string; departamento: string | null; empresa: string; convencao: string;
  usuario: { login: string; ativo: boolean } | null; estabilidade_vigente: { tipo: string; ate: string | null }[];
}
export interface Dependente { id_dependente: number; nome: string; data_nascimento: string; grau_parentesco: string; dependente_irrf: boolean; salario_familia: boolean; ativo: boolean }
export interface Pensao {
  id_pensao: number; beneficiario: string; tipo_calculo: "PERCENTUAL" | "VALOR"; valor: number; data_inicio: string; data_fim: string | null;
  banco: string | null; agencia: string | null; conta: string | null; chave_pix: string | null; ativo: boolean;
}
export interface VinculoBeneficio {
  id_colaborador_beneficio: number; id_beneficio: number; data_inicio: string; data_fim: string | null; nome: string; tipo: string;
  forma_calculo: "VALOR" | "PERCENTUAL"; valor_beneficio: number; valor_mensal: number; status: "VIGENTE" | "ENCERRADA";
}
export interface Afastamento { id_afastamento: number; tipo: string; tipo_rotulo: string; data_inicio: string; data_fim: string | null; motivo: string | null }
export interface Estabilidade { id_estabilidade: number; tipo: string; data_inicio: string; prazo_vigencia: string | null; status: "VIGENTE" | "ENCERRADA" }
export interface AdmissaoResp extends Colaborador { usuario_criado: boolean; login?: string; senha_provisoria?: string; aviso?: string }

const B = "/";
function crud<T>(recurso: string) {
  return {
    listar: (p: P = {}) => http.get<Pagina<T>>("cadastro", `${B}${recurso}`, p),
    criar: (d: unknown) => http.post<T>("cadastro", `${B}${recurso}`, d),
    alterar: (id: number, d: unknown) => http.put<T>("cadastro", `${B}${recurso}/${id}`, d),
    inativar: (id: number) => http.post<T>("cadastro", `${B}${recurso}/${id}/inativar`),
    ativar: (id: number) => http.post<T>("cadastro", `${B}${recurso}/${id}/ativar`),
  };
}

export const cadastroApi = {
  opcoes: () => http.get<Opcoes>("cadastro", "/opcoes"),
  empresas: crud<Empresa>("empresas"),
  cargos: crud<Cargo>("cargos"),
  convencoes: crud<Convencao>("convencoes"),
  rubricas: crud<Rubrica>("rubricas"),
  beneficios: crud<Beneficio>("beneficios"),
  tabelasLegais: {
    listar: (tipo?: string) => http.get<TabelaLegal[]>("cadastro", "/tabelas-legais", { tipo }),
    criar: (d: unknown) => http.post<TabelaLegal>("cadastro", "/tabelas-legais", d),
    alterar: (id: number, d: unknown) => http.put<TabelaLegal>("cadastro", `/tabelas-legais/${id}`, d),
    excluir: (id: number) => http.delete<{ excluida: boolean }>("cadastro", `/tabelas-legais/${id}`),
  },
  colaboradores: {
    listar: (p: P = {}) => http.get<Pagina<ColaboradorLinha>>("cadastro", "/colaboradores", p),
    resumo: () => http.get<{ ativos: number; admissoes_mes: number; afastamentos_ativos: number; departamentos: string[] }>("cadastro", "/colaboradores/resumo"),
    obter: (id: number) => http.get<Colaborador>("cadastro", `/colaboradores/${id}`),
    admitir: (d: unknown) => http.post<AdmissaoResp>("cadastro", "/colaboradores", d),
    alterar: (id: number, d: unknown) => http.put<Colaborador>("cadastro", `/colaboradores/${id}`, d),
    demitir: (id: number, d: unknown) => http.post<Colaborador>("cadastro", `/colaboradores/${id}/demitir`, d),
    readmitir: (id: number, d: unknown) => http.post<Colaborador>("cadastro", `/colaboradores/${id}/readmitir`, d),
    inativar: (id: number) => http.post<Colaborador>("cadastro", `/colaboradores/${id}/inativar`),
    reativar: (id: number) => http.post<Colaborador>("cadastro", `/colaboradores/${id}/reativar`),
  },
  dependentes: {
    listar: (id: number) => http.get<Dependente[]>("cadastro", `/colaboradores/${id}/dependentes`),
    criar: (id: number, d: unknown) => http.post<Dependente>("cadastro", `/colaboradores/${id}/dependentes`, d),
    alterar: (id: number, dep: number, d: unknown) => http.put<Dependente>("cadastro", `/colaboradores/${id}/dependentes/${dep}`, d),
    inativar: (id: number, dep: number) => http.post<Dependente>("cadastro", `/colaboradores/${id}/dependentes/${dep}/inativar`),
    ativar: (id: number, dep: number) => http.post<Dependente>("cadastro", `/colaboradores/${id}/dependentes/${dep}/ativar`),
  },
  pensao: {
    obter: (id: number) => http.get<Pensao | null>("cadastro", `/colaboradores/${id}/pensao`),
    criar: (id: number, d: unknown) => http.post<Pensao>("cadastro", `/colaboradores/${id}/pensao`, d),
    alterar: (id: number, d: unknown) => http.put<Pensao>("cadastro", `/colaboradores/${id}/pensao`, d),
    inativar: (id: number) => http.post<Pensao>("cadastro", `/colaboradores/${id}/pensao/inativar`),
  },
  vinculos: {
    listar: (id: number) => http.get<VinculoBeneficio[]>("cadastro", `/colaboradores/${id}/beneficios`),
    vincular: (id: number, d: unknown) => http.post<VinculoBeneficio>("cadastro", `/colaboradores/${id}/beneficios`, d),
    encerrar: (id: number, v: number, data_fim: string) => http.post<VinculoBeneficio>("cadastro", `/colaboradores/${id}/beneficios/${v}/encerrar`, { data_fim }),
  },
  afastamentos: {
    listar: (id: number) => http.get<Afastamento[]>("cadastro", `/colaboradores/${id}/afastamentos`),
    criar: (id: number, d: unknown) => http.post<Afastamento>("cadastro", `/colaboradores/${id}/afastamentos`, d),
    alterar: (id: number, a: number, d: unknown) => http.put<Afastamento>("cadastro", `/colaboradores/${id}/afastamentos/${a}`, d),
    encerrar: (id: number, a: number, data_fim: string) => http.post<Afastamento>("cadastro", `/colaboradores/${id}/afastamentos/${a}/encerrar`, { data_fim }),
    excluir: (id: number, a: number) => http.delete<unknown>("cadastro", `/colaboradores/${id}/afastamentos/${a}`),
  },
  estabilidades: {
    listar: (id: number) => http.get<Estabilidade[]>("cadastro", `/colaboradores/${id}/estabilidades`),
    criar: (id: number, d: unknown) => http.post<Estabilidade>("cadastro", `/colaboradores/${id}/estabilidades`, d),
    alterar: (id: number, e: number, d: unknown) => http.put<Estabilidade>("cadastro", `/colaboradores/${id}/estabilidades/${e}`, d),
    encerrar: (id: number, e: number) => http.post<Estabilidade>("cadastro", `/colaboradores/${id}/estabilidades/${e}/encerrar`),
  },
};
