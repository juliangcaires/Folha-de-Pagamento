import { Colaborador, Opcoes } from "../../api/cadastro";
import { CampoCfg } from "../../components/FormularioDinamico";

export const GRAUS = ["Filho(a)", "Cônjuge", "Companheiro(a)", "Pai", "Mãe", "Enteado(a)", "Irmão(ã)", "Outro"].map((g) => ({ valor: g, rotulo: g }));

export const camposPessoais: CampoCfg[] = [
  { nome: "nome_completo", rotulo: "Nome completo", tipo: "texto", obrigatorio: true, largura: 2, maxLength: 150 },
  { nome: "cpf", rotulo: "CPF", tipo: "cpf", obrigatorio: true },
  { nome: "data_nascimento", rotulo: "Data de nascimento", tipo: "data", obrigatorio: true },
  { nome: "email", rotulo: "E-mail", tipo: "email", maxLength: 100 },
  { nome: "telefone", rotulo: "Telefone", tipo: "telefone" },
  { nome: "rg", rotulo: "Documento de identidade (RG)", tipo: "texto", maxLength: 20 },
  { nome: "endereco", rotulo: "Endereço residencial", tipo: "texto", largura: 2, maxLength: 200 },
];

export const camposBancarios: CampoCfg[] = [
  { nome: "banco", rotulo: "Banco", tipo: "texto", maxLength: 10 },
  { nome: "agencia", rotulo: "Agência", tipo: "texto", maxLength: 10 },
  { nome: "conta", rotulo: "Conta", tipo: "texto", maxLength: 20 },
  { nome: "chave_pix", rotulo: "Chave PIX", tipo: "texto", maxLength: 100 },
];

export function camposContrato(o: Opcoes | undefined, admissao: boolean): CampoCfg[] {
  return [
    ...(admissao ? [{ nome: "id_empresa", rotulo: "Empresa", tipo: "select", obrigatorio: true, largura: 2,
      opcoes: (o?.empresas ?? []).map((e) => ({ valor: e.id_empresa, rotulo: e.nome_empresa })) } as CampoCfg] : []),
    { nome: "id_cargo", rotulo: "Cargo", tipo: "select", obrigatorio: true, opcoes: (o?.cargos ?? []).map((c) => ({ valor: c.id_cargo, rotulo: `${c.nome_cargo}${c.departamento ? ` · ${c.departamento}` : ""}` })) },
    { nome: "id_cct", rotulo: "Convenção coletiva", tipo: "select", obrigatorio: true, opcoes: (o?.convencoes ?? []).map((c) => ({ valor: c.id_cct, rotulo: `${c.sindicato.split(" - ")[0]} (${c.vigencia_inicio.slice(0, 4)}/${c.vigencia_fim.slice(0, 4)})` })) },
    { nome: "matricula", rotulo: "Matrícula", tipo: "texto", maxLength: 20, dica: admissao ? "Vazio = gerada automaticamente." : undefined },
    { nome: "data_admissao", rotulo: "Data de admissão", tipo: "data", obrigatorio: true },
    { nome: "salario", rotulo: "Salário contratual (R$)", tipo: "dinheiro", obrigatorio: true },
    { nome: "jornada_trabalho", rotulo: "Jornada de trabalho", tipo: "texto", maxLength: 50, dica: "Formato \"220 h/mês\": o motor de cálculo lê as horas mensais daqui." },
  ];
}

/** O PUT do colaborador exige o cadastro completo: mescla o atual com as alterações da aba. */
export function payloadColaborador(c: Colaborador, parcial: Record<string, unknown>) {
  const base = {
    id_empresa: c.id_empresa, id_cargo: c.id_cargo, id_cct: c.id_cct, matricula: c.matricula, cpf: c.cpf, nome_completo: c.nome_completo,
    rg: c.rg, data_nascimento: c.data_nascimento, endereco: c.endereco, telefone: c.telefone, email: c.email, data_admissao: c.data_admissao,
    salario: c.salario, jornada_trabalho: c.jornada_trabalho, banco: c.banco, agencia: c.agencia, conta: c.conta, chave_pix: c.chave_pix,
  };
  return { ...base, ...parcial };
}
