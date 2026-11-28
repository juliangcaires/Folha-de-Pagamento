import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { useState } from "react";
import { z } from "zod";
import { authApi, Perfil, ROTULO_PERFIL, Usuario } from "../../api/auth";
import { PageHeader } from "../../layout/AppLayout";
import { Drawer, Confirmar } from "../../components/Painel";
import { aplicarErrosApi, Campo, classeInput, mensagemErro, textoObrig, useFormulario } from "../../components/form";
import { Tabela, Paginacao } from "../../components/Tabela";
import { Card, ErroCarga, StatusBadge } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useAuth } from "../../auth/AuthContext";

const schema = z.object({
  login: z.string().trim().min(3, "O login deve ter no mínimo 3 caracteres."),
  nome_usuario: textoObrig("Nome"),
  senha: z.string().optional(),
  perfil_acesso: z.enum(["ADMINISTRADOR", "ANALISTA", "COLABORADOR"], { errorMap: () => ({ message: "Selecione o perfil de acesso." }) }),
  id_colaborador: z.preprocess((v) => (v === "" || v == null ? null : Number(v)), z.number().nullable()),
  ativo: z.boolean(),
});

function FormUsuario({ editando, onFim }: { editando: Usuario | null; onFim: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const semUsuario = useQuery({ queryKey: ["colab-sem-usuario"], queryFn: authApi.colaboradoresSemUsuario });
  const form = useFormulario(schema, {
    login: editando?.login ?? "", nome_usuario: editando?.nome_usuario ?? "", senha: "", perfil_acesso: (editando?.perfil_acesso ?? "ANALISTA") as Perfil,
    id_colaborador: editando?.id_colaborador ?? null, ativo: editando?.ativo ?? true,
  });
  const { register, handleSubmit, formState: { errors }, watch } = form;
  const perfil = watch("perfil_acesso");

  const salvar = useMutation({
    mutationFn: async (d: z.infer<typeof schema>) => {
      if (!editando) {
        if (!d.senha || d.senha.length < 6) throw Object.assign(new Error("A senha deve ter no mínimo 6 caracteres."), { campo: "senha" });
        return authApi.criarUsuario({ ...d, senha: d.senha } as never);
      }
      return authApi.alterarUsuario(editando.id_usuario, { nome_usuario: d.nome_usuario, perfil_acesso: d.perfil_acesso,
        id_colaborador: d.id_colaborador, ativo: d.ativo, nova_senha: d.senha || undefined });
    },
    onSuccess: () => {
      toast.sucesso(editando ? "Usuário alterado." : "Usuário criado.");
      qc.invalidateQueries({ queryKey: ["usuarios"] });
      qc.invalidateQueries({ queryKey: ["colab-sem-usuario"] });
      onFim();
    },
    onError: (e) => {
      const campo = (e as { campo?: string }).campo;
      if (campo) form.setError(campo as "senha", { message: (e as Error).message });
      toast.erro(aplicarErrosApi(form, e));
    },
  });

  const opcoesColab = [...(semUsuario.data ?? [])];
  if (editando?.id_colaborador && editando.colaborador) opcoesColab.unshift({ id_colaborador: editando.id_colaborador, nome: editando.colaborador, matricula: null });

  return (
    <form id="form-usuario" onSubmit={handleSubmit((d) => salvar.mutate(d))} className="space-y-4" noValidate>
      <Campo rotulo="Login" obrigatorio erro={errors.login?.message as string}>
        <input className={classeInput(errors.login?.message as string)} disabled={!!editando} {...register("login")} />
      </Campo>
      <Campo rotulo="Nome" obrigatorio erro={errors.nome_usuario?.message as string}>
        <input className={classeInput(errors.nome_usuario?.message as string)} {...register("nome_usuario")} />
      </Campo>
      <Campo rotulo={editando ? "Nova senha" : "Senha"} obrigatorio={!editando} erro={errors.senha?.message as string}
        dica={editando ? "Deixe em branco para manter a senha atual." : "Mínimo de 6 caracteres."}>
        <input type="password" autoComplete="new-password" className={classeInput(errors.senha?.message as string)} {...register("senha")} />
      </Campo>
      <Campo rotulo="Perfil de acesso" obrigatorio erro={errors.perfil_acesso?.message as string}>
        <select className={classeInput()} {...register("perfil_acesso")}>
          {(Object.keys(ROTULO_PERFIL) as Perfil[]).map((p) => <option key={p} value={p}>{ROTULO_PERFIL[p]}</option>)}
        </select>
      </Campo>
      <Campo rotulo="Colaborador vinculado" obrigatorio={perfil === "COLABORADOR"} erro={errors.id_colaborador?.message as string}
        dica="Dá acesso ao portal de autoatendimento (holerites, férias, atestados).">
        <select className={classeInput(errors.id_colaborador?.message as string)} {...register("id_colaborador")}>
          <option value="">— Nenhum —</option>
          {opcoesColab.map((c) => <option key={c.id_colaborador} value={c.id_colaborador}>{c.nome}{c.matricula ? ` · ${c.matricula}` : ""}</option>)}
        </select>
      </Campo>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" {...register("ativo")} /> Usuário ativo (inativo não acessa o sistema)</label>
    </form>
  );
}

export default function Usuarios() {
  const qc = useQueryClient();
  const toast = useToast();
  const { usuario: eu } = useAuth();
  const [busca, setBusca] = useState("");
  const [pagina, setPagina] = useState(1);
  const [painel, setPainel] = useState<{ aberto: boolean; editando: Usuario | null }>({ aberto: false, editando: null });
  const [alvo, setAlvo] = useState<Usuario | null>(null);
  const q = useQuery({ queryKey: ["usuarios", busca, pagina], queryFn: () => authApi.usuarios({ busca, pagina, tamanho: 20 }) });

  const alternar = useMutation({
    mutationFn: (u: Usuario) => (u.ativo ? authApi.inativarUsuario(u.id_usuario) : authApi.ativarUsuario(u.id_usuario)),
    onSuccess: (u) => { toast.sucesso(u.ativo ? "Usuário reativado." : "Usuário inativado."); qc.invalidateQueries({ queryKey: ["usuarios"] }); setAlvo(null); },
    onError: (e) => { toast.erro(mensagemErro(e)); setAlvo(null); },
  });

  return (
    <>
      <PageHeader trilha={["Configurações & Auditoria", "Usuários"]} titulo="Usuários e perfis" subtitulo="Cadastre usuários, defina o perfil de acesso e inative quem não deve mais entrar."
        acoes={<button className="btn-primario" onClick={() => setPainel({ aberto: true, editando: null })}><Plus className="h-4 w-4" /> Novo usuário</button>} />
      <Card corpoClasse="p-0">
        <div className="border-b border-line p-4">
          <div className="relative max-w-sm">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
            <input className="input pl-9" placeholder="Buscar por login ou nome" value={busca} onChange={(e) => { setBusca(e.target.value); setPagina(1); }} aria-label="Buscar usuários" />
          </div>
        </div>
        {q.isError ? <ErroCarga erro={q.error} onTentar={() => q.refetch()} /> : (
          <>
            <Tabela<Usuario> carregando={q.isLoading} linhas={q.data?.itens} chaveLinha={(u) => u.id_usuario}
              colunas={[
                { chave: "login", titulo: "Login", render: (u) => <b>{u.login}</b> },
                { chave: "nome_usuario", titulo: "Nome" },
                { chave: "perfil", titulo: "Perfil", render: (u) => <StatusBadge status={u.perfil_acesso} /> },
                { chave: "colaborador", titulo: "Colaborador vinculado", render: (u) => u.colaborador ?? "—" },
                { chave: "ativo", titulo: "Situação", render: (u) => <StatusBadge status={u.ativo} /> },
                { chave: "acoes", titulo: "", alinhar: "right", render: (u) => (
                  <span className="flex justify-end gap-4">
                    <button className="btn-link" onClick={() => setPainel({ aberto: true, editando: u })}>Editar</button>
                    <button className="btn-link" disabled={u.id_usuario === eu?.id_usuario}
                      title={u.id_usuario === eu?.id_usuario ? "Você não pode inativar o seu próprio usuário" : undefined}
                      onClick={() => setAlvo(u)}>{u.ativo ? "Inativar" : "Reativar"}</button>
                  </span>) },
              ]} />
            {q.data && <Paginacao pagina={q.data.pagina} paginas={q.data.paginas} total={q.data.total} onMudar={setPagina} />}
          </>
        )}
      </Card>
      <Drawer aberto={painel.aberto} onFechar={() => setPainel({ aberto: false, editando: null })}
        titulo={painel.editando ? `Editar ${painel.editando.login}` : "Novo usuário"} subtitulo="Campos com * são obrigatórios."
        rodape={<><button className="btn-secundario" onClick={() => setPainel({ aberto: false, editando: null })}>Cancelar</button>
          <button className="btn-primario" type="submit" form="form-usuario">Salvar</button></>}>
        {painel.aberto && <FormUsuario editando={painel.editando} onFim={() => setPainel({ aberto: false, editando: null })} />}
      </Drawer>
      <Confirmar aberto={!!alvo} titulo={alvo?.ativo ? "Inativar usuário" : "Reativar usuário"} perigo={alvo?.ativo} carregando={alternar.isPending}
        confirmar={alvo?.ativo ? "Inativar" : "Reativar"} onCancelar={() => setAlvo(null)} onConfirmar={() => alvo && alternar.mutate(alvo)}
        texto={alvo?.ativo ? <>O usuário <b>{alvo?.login}</b> perderá o acesso ao sistema imediatamente. Os registros dele são mantidos.</> : <>O usuário <b>{alvo?.login}</b> voltará a poder entrar.</>} />
    </>
  );
}
