import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AdmissaoResp, cadastroApi } from "../../api/cadastro";
import { FormularioDinamico } from "../../components/FormularioDinamico";
import { Drawer, Modal } from "../../components/Painel";
import { useToast } from "../../components/Toast";
import { hojeISO } from "../../utils/formatar";
import { camposBancarios, camposContrato, camposPessoais } from "./camposColaborador";

export default function AdmissaoDrawer({ aberto, onFechar }: { aberto: boolean; onFechar: () => void }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const toast = useToast();
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes, enabled: aberto });
  const [resultado, setResultado] = useState<AdmissaoResp | null>(null);
  const campos = [
    ...camposContrato(opcoes.data, true),
    ...camposPessoais,
    ...camposBancarios,
    { nome: "criar_usuario", rotulo: "Criar usuário do portal do colaborador (gera uma senha provisória)", tipo: "bool" as const },
  ];
  // Convenção vigente e empresa principal como sugestão.
  const hoje = hojeISO();
  const cct = opcoes.data?.convencoes.find((c) => c.vigencia_inicio <= hoje && c.vigencia_fim >= hoje) ?? opcoes.data?.convencoes[0];
  const valores = { id_empresa: opcoes.data?.empresas[0]?.id_empresa, id_cct: cct?.id_cct, data_admissao: hoje, jornada_trabalho: "220 h/mês", criar_usuario: true };

  const salvar = async (v: Record<string, unknown>) => {
    const r = await cadastroApi.colaboradores.admitir(v);
    qc.invalidateQueries({ queryKey: ["colaboradores"] });
    qc.invalidateQueries({ queryKey: ["colab-resumo"] });
    toast.sucesso("Colaborador admitido.");
    if (r.aviso) toast.info(r.aviso);
    onFechar();
    if (r.usuario_criado) setResultado(r); else nav(`/colaboradores/${r.id_colaborador}/dados`);
  };

  return (
    <>
      <Drawer aberto={aberto} onFechar={onFechar} titulo="Admitir colaborador" subtitulo="Campos com * são obrigatórios. Dependentes e benefícios são cadastrados na ficha, depois de salvar." largura="max-w-2xl"
        rodape={<><button className="btn-secundario" onClick={onFechar}>Cancelar</button><button className="btn-primario" type="submit" form="form-admissao">Admitir</button></>}>
        {aberto && opcoes.data && <FormularioDinamico id="form-admissao" campos={campos} valores={valores} onSalvar={salvar} />}
      </Drawer>
      <Modal aberto={!!resultado} titulo="Colaborador admitido" onFechar={() => { const r = resultado; setResultado(null); if (r) nav(`/colaboradores/${r.id_colaborador}/dados`); }}
        rodape={<button className="btn-primario" onClick={() => { const r = resultado; setResultado(null); if (r) nav(`/colaboradores/${r.id_colaborador}/dados`); }}>Abrir a ficha</button>}>
        <p><b>{resultado?.nome_completo}</b> foi admitido(a) com a matrícula <b>{resultado?.matricula}</b>.</p>
        <div className="mt-3 rounded-lg bg-surface p-3">
          <p className="text-xs uppercase tracking-wide text-ink-muted">Acesso ao portal</p>
          <p className="mt-1">Login: <b>{resultado?.login}</b></p>
          <p>Senha provisória: <b className="font-mono">{resultado?.senha_provisoria}</b></p>
          <p className="mt-2 text-xs text-ink-muted">Anote agora: a senha não será exibida novamente.</p>
        </div>
      </Modal>
    </>
  );
}
