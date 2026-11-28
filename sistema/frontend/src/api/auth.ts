import { http, Pagina } from "./http";

export type Perfil = "ADMINISTRADOR" | "ANALISTA" | "COLABORADOR";

export const ROTULO_PERFIL: Record<Perfil, string> = {
  ADMINISTRADOR: "Administrador do Sistema",
  ANALISTA: "Analista de Folha de Pagamento",
  COLABORADOR: "Colaborador",
};

export interface Sessao {
  id_usuario: number;
  login: string;
  nome: string;
  perfil: Perfil;
  id_colaborador: number | null;
  colaborador: { id_colaborador: number; nome: string; matricula: string | null; id_empresa: number; empresa: string | null; cargo: string | null } | null;
}

export interface Usuario {
  id_usuario: number;
  login: string;
  nome_usuario: string;
  perfil_acesso: Perfil;
  id_colaborador: number | null;
  colaborador: string | null;
  ativo: boolean;
}

export interface UsuarioForm {
  login: string;
  nome_usuario: string;
  senha?: string;
  nova_senha?: string;
  perfil_acesso: Perfil;
  id_colaborador: number | null;
  ativo: boolean;
}

export const authApi = {
  login: (login: string, senha: string) => http.login<{ token: string; usuario: Sessao }>({ login, senha }),
  me: () => http.get<Sessao>("auth", "/me"),
  usuarios: (params: Record<string, string | number | boolean | undefined>) => http.get<Pagina<Usuario>>("auth", "/usuarios", params),
  colaboradoresSemUsuario: () => http.get<{ id_colaborador: number; nome: string; matricula: string | null }[]>("auth", "/colaboradores-sem-usuario"),
  criarUsuario: (d: UsuarioForm) => http.post<Usuario>("auth", "/usuarios", d),
  alterarUsuario: (id: number, d: Partial<UsuarioForm>) => http.put<Usuario>("auth", `/usuarios/${id}`, d),
  inativarUsuario: (id: number) => http.post<Usuario>("auth", `/usuarios/${id}/inativar`),
  ativarUsuario: (id: number) => http.post<Usuario>("auth", `/usuarios/${id}/ativar`),
};
