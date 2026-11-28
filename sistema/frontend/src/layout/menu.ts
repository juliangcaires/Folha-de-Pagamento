import {
  Banknote, BarChart3, Building2, CalendarDays, Calculator, ClipboardCheck, FileText, FolderOpen, LayoutDashboard, LucideIcon,
  Plug, ScrollText, Send, ShieldCheck, Table2, UserCog, Users, Award, Gift, Layers, Briefcase, Scale, UserSquare2, Stethoscope, Palmtree,
} from "lucide-react";
import { Perfil } from "../api/auth";

export interface ItemMenu { rotulo: string; rota?: string; icone: LucideIcon; filhos?: { rotulo: string; rota: string; icone: LucideIcon }[]; fim?: boolean }
export interface GrupoMenu { titulo: string; itens: ItemMenu[] }

const portal: GrupoMenu = {
  titulo: "AUTOATENDIMENTO",
  itens: [
    { rotulo: "Meu portal", rota: "/portal", icone: LayoutDashboard, fim: true },
    { rotulo: "Meus holerites", rota: "/portal/holerites", icone: FileText },
    { rotulo: "Minhas férias", rota: "/portal/ferias", icone: Palmtree },
    { rotulo: "Atestados médicos", rota: "/portal/atestados", icone: Stethoscope },
    { rotulo: "Meus dados", rota: "/portal/meus-dados", icone: UserSquare2 },
  ],
};

const analista: GrupoMenu = {
  titulo: "WORKSPACE",
  itens: [
    { rotulo: "Dashboard", rota: "/", icone: LayoutDashboard, fim: true },
    {
      rotulo: "Colaboradores & Cadastros", icone: Users, rota: "/colaboradores",
      filhos: [
        { rotulo: "Colaboradores", rota: "/colaboradores", icone: Users },
        { rotulo: "Empresas", rota: "/cadastros/empresas", icone: Building2 },
        { rotulo: "Cargos", rota: "/cadastros/cargos", icone: Briefcase },
        { rotulo: "Convenções coletivas", rota: "/cadastros/convencoes", icone: Scale },
        { rotulo: "Rubricas", rota: "/cadastros/rubricas", icone: Layers },
        { rotulo: "Benefícios", rota: "/cadastros/beneficios", icone: Gift },
        { rotulo: "Tabelas legais", rota: "/cadastros/tabelas-legais", icone: Table2 },
      ],
    },
    { rotulo: "Competência & Lançamentos", rota: "/competencia", icone: CalendarDays },
    { rotulo: "Motor de Cálculo", rota: "/calculo", icone: Calculator },
    { rotulo: "Analisar solicitações", rota: "/solicitacoes", icone: ClipboardCheck },
    { rotulo: "Transmissões Governamentais", rota: "/transmissoes", icone: Send },
    { rotulo: "Integrações", rota: "/integracoes", icone: Plug },
    {
      rotulo: "Relatórios & Guias", icone: BarChart3, rota: "/relatorios",
      filhos: [
        { rotulo: "Relatórios gerenciais", rota: "/relatorios", icone: BarChart3 },
        { rotulo: "Documentos e guias", rota: "/documentos", icone: FolderOpen },
      ],
    },
  ],
};

const admin: GrupoMenu = {
  titulo: "CONFIGURAÇÕES & AUDITORIA",
  itens: [
    { rotulo: "Usuários e perfis", rota: "/admin/usuarios", icone: UserCog },
    { rotulo: "Certificado digital", rota: "/admin/certificado", icone: ShieldCheck },
    { rotulo: "Log de auditoria", rota: "/admin/auditoria", icone: ScrollText },
  ],
};

export function menuDoPerfil(perfil: Perfil, temColaborador: boolean): GrupoMenu[] {
  const g: GrupoMenu[] = [];
  if (perfil === "ANALISTA") g.push(analista);
  if (perfil === "ADMINISTRADOR") g.push(admin);
  if (perfil === "COLABORADOR" || temColaborador) g.push(portal);
  return g;
}

export { Award, Banknote };
