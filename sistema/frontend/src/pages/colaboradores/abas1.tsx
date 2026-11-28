import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { cadastroApi } from "../../api/cadastro";
import { ApiError } from "../../api/http";
import { FormularioDinamico } from "../../components/FormularioDinamico";
import { Confirmar, Modal } from "../../components/Painel";
import { useToast } from "../../components/Toast";
import { Card, Dado, StatusBadge } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { useQuery } from "@tanstack/react-query";
import { dataBR, hojeISO, moeda, tempoDeEmpresa } from "../../utils/formatar";
import { camposBancarios, camposContrato, camposPessoais, payloadColaborador } from "./camposColaborador";
import { useColaborador } from "./Ficha";

function useSalvarColaborador() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  return async (parcial: Record<string, unknown>) => {
    await cadastroApi.colaboradores.alterar(c.id_colaborador, payloadColaborador(c, parcial));
    toast.sucesso("Dados do colaborador salvos.");
    qc.invalidateQueries({ queryKey: ["colaborador", c.id_colaborador] });
    qc.invalidateQueries({ queryKey: ["colaboradores"] });
    qc.invalidateQueries({ queryKey: ["historico", c.id_colaborador] });
  };
}

export function AbaDados() {
  const c = useColaborador();
  const salvar = useSalvarColaborador();
  return (
    <Card titulo="Informações pessoais" subtitulo="Campos com * são obrigatórios."
      acoes={<button className="btn-primario" type="submit" form="form-dados">Salvar alterações</button>}>
      <div className="mt-2"><FormularioDinamico id="form-dados" campos={camposPessoais} valores={c} onSalvar={salvar} /></div>
    </Card>
  );
}

export function AbaContrato() {
  const c = useColaborador();
  const qc = useQueryClient();
  const toast = useToast();
  const nav = useNavigate();
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes });
  const salvar = useSalvarColaborador();
  const [demitir, setDemitir] = useState(false);
  const [readmitir, setReadmitir] = useState(false);
  const [inativar, setInativar] = useState(false);
  const refrescar = () => { qc.invalidateQueries({ queryKey: ["colaborador", c.id_colaborador] }); qc.invalidateQueries({ queryKey: ["colaboradores"] }); qc.invalidateQueries({ queryKey: ["colab-resumo"] }); };
  const alternar = useMutation({
    mutationFn: () => (c.situacao === "ATIVO" ? cadastroApi.colaboradores.inativar(c.id_colaborador) : cadastroApi.colaboradores.reativar(c.id_colaborador)),
    onSuccess: () => { toast.sucesso(c.situacao === "ATIVO" ? "Colaborador inativado." : "Colaborador reativado."); refrescar(); setInativar(false); },
    onError: (e) => { toast.erro(mensagemErro(e)); setInativar(false); },
  });
  const campos = [...camposContrato(opcoes.data, false), ...camposBancarios];
  const semBanco = !c.chave_pix && !(c.banco && c.agencia && c.conta);

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
      <Card titulo="Vínculo e dados contratuais" subtitulo="Informações que orientam o cálculo da folha."
        acoes={<button className="btn-primario" type="submit" form="form-contrato" disabled={c.situacao === "DESLIGADO"}>Salvar alterações</button>}>
        <div className="mt-2">
          {opcoes.data && <FormularioDinamico id="form-contrato" campos={campos} valores={c} onSalvar={salvar} />}
          {semBanco && <p className="mt-4 rounded-lg bg-warn-bg px-3 py-2 text-sm text-warn-fg">Sem dados bancários: o colaborador ficará de fora da remessa bancária.</p>}
        </div>
      </Card>
      <div className="space-y-6">
        <Card titulo="Situação do vínculo" acoes={<StatusBadge status={c.situacao} />}>
          <div className="mt-3 space-y-3">
            <Dado rotulo="Empresa">{c.empresa}</Dado>
            <Dado rotulo="Convenção coletiva">{c.convencao}</Dado>
            <Dado rotulo="Tempo de empresa">{tempoDeEmpresa(c.data_admissao, c.data_demissao)}</Dado>
            <Dado rotulo="Salário contratual">{moeda(c.salario)}</Dado>
            {c.situacao === "DESLIGADO" && <><Dado rotulo="Data de demissão">{dataBR(c.data_demissao)}</Dado><Dado rotulo="Motivo">{c.motivo_demissao}</Dado></>}
            <Dado rotulo="Usuário do portal">{c.usuario ? <>{c.usuario.login} {c.usuario.ativo ? "" : "(inativo)"}</> : "Sem usuário"}</Dado>
          </div>
          <div className="mt-5 flex flex-col gap-2 border-t border-line pt-4">
            {c.situacao === "ATIVO" && <button className="btn-perigo" onClick={() => setDemitir(true)}>Registrar demissão</button>}
            {c.situacao === "DESLIGADO" && <button className="btn-secundario" onClick={() => setReadmitir(true)}>Readmitir colaborador</button>}
            {c.situacao === "ATIVO" && <button className="btn-secundario" onClick={() => setInativar(true)}>Inativar cadastro</button>}
            {c.situacao === "INATIVO" && <button className="btn-secundario" onClick={() => setInativar(true)}>Reativar cadastro</button>}
          </div>
        </Card>
      </div>
      <DemissaoModal aberto={demitir} onFechar={() => setDemitir(false)} onFeito={() => { setDemitir(false); refrescar(); toast.sucesso("Demissão registrada."); }} />
      <ReadmissaoModal aberto={readmitir} onFechar={() => setReadmitir(false)} onFeito={() => { setReadmitir(false); refrescar(); toast.sucesso("Readmissão registrada."); nav(`/colaboradores/${c.id_colaborador}/contrato`); }} />
      <Confirmar aberto={inativar} titulo={c.situacao === "ATIVO" ? "Inativar cadastro" : "Reativar cadastro"} perigo={c.situacao === "ATIVO"} carregando={alternar.isPending}
        onCancelar={() => setInativar(false)} onConfirmar={() => alternar.mutate()} confirmar={c.situacao === "ATIVO" ? "Inativar" : "Reativar"}
        texto={c.situacao === "ATIVO" ? "O colaborador deixa de entrar nos próximos cálculos e o usuário dele perde o acesso. O histórico é mantido." : "O colaborador volta a entrar nos cálculos."} />
    </div>
  );
}

function DemissaoModal({ aberto, onFechar, onFeito }: { aberto: boolean; onFechar: () => void; onFeito: () => void }) {
  const c = useColaborador();
  const toast = useToast();
  const [aviso, setAviso] = useState<{ corpo: Record<string, unknown>; texto: string } | null>(null);
  const enviar = async (v: Record<string, unknown>, confirmar = false) => {
    try {
      await cadastroApi.colaboradores.demitir(c.id_colaborador, { ...v, confirmar_estabilidade: confirmar });
      setAviso(null);
      onFeito();
    } catch (e) {
      if (e instanceof ApiError && e.erro === "estabilidade_vigente") { setAviso({ corpo: v, texto: e.message }); return; }
      throw e;
    }
  };
  return (
    <>
      <Modal aberto={aberto && !aviso} onFechar={onFechar} titulo="Registrar demissão" largura="max-w-lg"
        rodape={<><button className="btn-secundario" onClick={onFechar}>Cancelar</button><button className="btn-perigo" type="submit" form="form-demissao">Registrar demissão</button></>}>
        <p className="mb-4">Colaborador: <b>{c.nome_completo}</b> · admitido em {dataBR(c.data_admissao)}.</p>
        <FormularioDinamico id="form-demissao" colunas={1} onSalvar={(v) => enviar(v)} valores={{ data_demissao: hojeISO() }}
          campos={[{ nome: "data_demissao", rotulo: "Data de demissão", tipo: "data", obrigatorio: true },
            { nome: "motivo_demissao", rotulo: "Motivo", tipo: "texto", obrigatorio: true, maxLength: 200 }]} />
      </Modal>
      <Modal aberto={!!aviso} onFechar={() => setAviso(null)} titulo="Estabilidade provisória vigente"
        rodape={<><button className="btn-secundario" onClick={() => setAviso(null)}>Voltar</button>
          <button className="btn-perigo" onClick={() => aviso && enviar(aviso.corpo, true).catch((e) => { setAviso(null); toast.erro(mensagemErro(e)); })}>Confirmar mesmo assim</button></>}>
        <p className="text-base font-semibold text-ink">{aviso?.texto}</p>
        <p className="mt-2">Desligar durante a estabilidade pode gerar obrigações trabalhistas. A confirmação fica registrada na auditoria.</p>
      </Modal>
    </>
  );
}

function ReadmissaoModal({ aberto, onFechar, onFeito }: { aberto: boolean; onFechar: () => void; onFeito: () => void }) {
  const c = useColaborador();
  const opcoes = useQuery({ queryKey: ["opcoes"], queryFn: cadastroApi.opcoes, enabled: aberto });
  return (
    <Modal aberto={aberto} onFechar={onFechar} titulo="Readmitir colaborador" largura="max-w-lg"
      rodape={<><button className="btn-secundario" onClick={onFechar}>Cancelar</button><button className="btn-primario" type="submit" form="form-readmissao">Readmitir</button></>}>
      {opcoes.data && <FormularioDinamico id="form-readmissao" colunas={1} valores={{ data_admissao: hojeISO(), id_cargo: c.id_cargo, salario: c.salario }}
        onSalvar={async (v) => { await cadastroApi.colaboradores.readmitir(c.id_colaborador, v); onFeito(); }}
        campos={[{ nome: "data_admissao", rotulo: "Nova data de admissão", tipo: "data", obrigatorio: true },
          { nome: "id_cargo", rotulo: "Cargo", tipo: "select", obrigatorio: true, opcoes: opcoes.data.cargos.map((x) => ({ valor: x.id_cargo, rotulo: x.nome_cargo })) },
          { nome: "salario", rotulo: "Salário (R$)", tipo: "dinheiro", obrigatorio: true }]} />}
    </Modal>
  );
}
