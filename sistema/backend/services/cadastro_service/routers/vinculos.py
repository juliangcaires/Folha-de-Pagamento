"""Vínculos do colaborador: dependentes, pensão alimentícia, benefícios, afastamentos e estabilidades."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from common.auth import Contexto, exige_perfil
from common.erros import Conflito, ErroNegocio, ErroValidacao
from common.modelos import (Afastamento, Beneficio, Colaborador, ColaboradorBeneficio, Dependente, EstabilidadeProvisoria,
                            PensaoAlimenticia, linha_para_dict)
from common.dinheiro import arredondar
from common.tempo import hoje

from ..schemas.cadastro import (ROTULO_AFASTAMENTO, AfastamentoIn, BeneficioColabIn, DependenteIn, EncerrarIn, EstabilidadeIn, PensaoIn)
from ..util import exigir, gravar_alteracao, gravar_novo, sobrepoe

router = APIRouter()
ANALISTA = exige_perfil("ANALISTA")


def _colab(ctx: Contexto, id_: int) -> Colaborador:
    return exigir(ctx, Colaborador, id_, "Colaborador")


def _filho(ctx: Contexto, modelo, id_filho: int, id_col: int, rotulo: str):
    obj = exigir(ctx, modelo, id_filho, rotulo)
    if obj.id_colaborador != id_col:
        from common.erros import NaoEncontrado
        raise NaoEncontrado(f"{rotulo} não encontrado(a) para este colaborador.")
    return obj


# ------------------------------------------------------------------------------- dependentes
F_DEP = "Manter Dependente"


@router.get("/colaboradores/{id_}/dependentes")
def listar_dependentes(id_: int, ctx: Contexto = Depends(ANALISTA)):
    _colab(ctx, id_)
    q = select(Dependente).where(Dependente.id_colaborador == id_).order_by(Dependente.ativo.desc(), Dependente.nome)
    return [linha_para_dict(d) for d in ctx.sessao.scalars(q)]


@router.post("/colaboradores/{id_}/dependentes", status_code=201)
def criar_dependente(id_: int, d: DependenteIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    return gravar_novo(ctx, Dependente(id_colaborador=id_, **d.model_dump()), F_DEP, f"Incluiu o dependente '{d.nome}' de '{c.nome_completo}'")


@router.put("/colaboradores/{id_}/dependentes/{id_dep}")
def alterar_dependente(id_: int, id_dep: int, d: DependenteIn, ctx: Contexto = Depends(ANALISTA)):
    obj = _filho(ctx, Dependente, id_dep, id_, "Dependente")
    return gravar_alteracao(ctx, obj, d.model_dump(), F_DEP, f"Alterou o dependente '{d.nome}'")


@router.post("/colaboradores/{id_}/dependentes/{id_dep}/inativar")
def inativar_dependente(id_: int, id_dep: int, ctx: Contexto = Depends(ANALISTA)):
    obj = _filho(ctx, Dependente, id_dep, id_, "Dependente")
    return gravar_alteracao(ctx, obj, {"ativo": False}, F_DEP, f"Inativou o dependente '{obj.nome}'")


@router.post("/colaboradores/{id_}/dependentes/{id_dep}/ativar")
def ativar_dependente(id_: int, id_dep: int, ctx: Contexto = Depends(ANALISTA)):
    obj = _filho(ctx, Dependente, id_dep, id_, "Dependente")
    return gravar_alteracao(ctx, obj, {"ativo": True}, F_DEP, f"Reativou o dependente '{obj.nome}'")


# ---------------------------------------------------------------------------------- pensão
F_PEN = "Manter Pensão Alimentícia"


def _checar_bancarios(d: PensaoIn) -> None:
    """Caso de uso: devem ser informados os dados bancários do beneficiário (conta completa ou chave PIX)."""
    conta_ok = bool(d.banco and d.agencia and d.conta)
    if not conta_ok and not d.chave_pix:
        msg = "Informe os dados bancários do beneficiário (banco, agência e conta) ou a chave PIX."
        raise ErroValidacao(msg, campos={"banco": msg, "chave_pix": msg})


@router.get("/colaboradores/{id_}/pensao")
def obter_pensao(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    p = ctx.sessao.scalar(select(PensaoAlimenticia).where(PensaoAlimenticia.id_colaborador == id_))
    if p is None:
        return None
    # Dado sigiloso: a consulta também gera log (RN7).
    ctx.log_e_commit(F_PEN, f"Consultou a pensão alimentícia de '{c.nome_completo}' (dado sigiloso)", None, {"id_pensao": p.id_pensao})
    return linha_para_dict(p)


@router.post("/colaboradores/{id_}/pensao", status_code=201)
def criar_pensao(id_: int, d: PensaoIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    _checar_bancarios(d)
    if ctx.sessao.scalar(select(PensaoAlimenticia.id_pensao).where(PensaoAlimenticia.id_colaborador == id_)):
        raise Conflito("O colaborador já possui pensão alimentícia (no máximo uma). Altere a existente.", codigo="duplicidade",
                       campos={"id_colaborador": "Já existe pensão para este colaborador."})
    return gravar_novo(ctx, PensaoAlimenticia(id_colaborador=id_, **d.model_dump()), F_PEN, f"Incluiu a pensão alimentícia de '{c.nome_completo}'")


@router.put("/colaboradores/{id_}/pensao")
def alterar_pensao(id_: int, d: PensaoIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    _checar_bancarios(d)
    p = ctx.sessao.scalar(select(PensaoAlimenticia).where(PensaoAlimenticia.id_colaborador == id_))
    if p is None:
        from common.erros import NaoEncontrado
        raise NaoEncontrado("O colaborador não possui pensão alimentícia.")
    return gravar_alteracao(ctx, p, d.model_dump(), F_PEN, f"Alterou a pensão alimentícia de '{c.nome_completo}'")


@router.post("/colaboradores/{id_}/pensao/inativar")
def inativar_pensao(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    p = ctx.sessao.scalar(select(PensaoAlimenticia).where(PensaoAlimenticia.id_colaborador == id_))
    if p is None:
        from common.erros import NaoEncontrado
        raise NaoEncontrado("O colaborador não possui pensão alimentícia.")
    return gravar_alteracao(ctx, p, {"ativo": False}, F_PEN, f"Inativou a pensão alimentícia de '{c.nome_completo}'")


# ------------------------------------------------------------------------ benefícios do colaborador
F_BEN = "Manter Benefício"


def _vinculo_dict(v: ColaboradorBeneficio, b: Beneficio, salario) -> dict:
    mensal = arredondar(salario * b.valor / 100) if b.forma_calculo == "PERCENTUAL" else b.valor
    h = hoje()
    vigente = v.data_inicio <= h and (v.data_fim is None or v.data_fim >= h)
    return {**linha_para_dict(v), "nome": b.nome, "tipo": b.tipo, "forma_calculo": b.forma_calculo, "valor_beneficio": b.valor,
            "valor_mensal": mensal, "status": "VIGENTE" if vigente else "ENCERRADA"}


@router.get("/colaboradores/{id_}/beneficios")
def listar_beneficios_colab(id_: int, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    q = (select(ColaboradorBeneficio, Beneficio).join(Beneficio, Beneficio.id_beneficio == ColaboradorBeneficio.id_beneficio)
         .where(ColaboradorBeneficio.id_colaborador == id_).order_by(ColaboradorBeneficio.data_inicio.desc()))
    return [_vinculo_dict(v, b, c.salario) for v, b in ctx.sessao.execute(q)]


@router.post("/colaboradores/{id_}/beneficios", status_code=201)
def vincular_beneficio(id_: int, d: BeneficioColabIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    b = exigir(ctx, Beneficio, d.id_beneficio, "Benefício")
    if not b.ativo:
        raise ErroNegocio("Benefício inativo: escolha um benefício ativo.", campos={"id_beneficio": "Benefício inativo."})
    for o in ctx.sessao.scalars(select(ColaboradorBeneficio).where(ColaboradorBeneficio.id_colaborador == id_,
                                                                   ColaboradorBeneficio.id_beneficio == d.id_beneficio)):
        if sobrepoe(d.data_inicio, d.data_fim, o.data_inicio, o.data_fim):
            raise Conflito(f"O colaborador já possui o benefício '{b.nome}' vigente neste período.", codigo="duplicidade",
                           campos={"data_inicio": "Período sobreposto a outro vínculo do mesmo benefício."})
    dados = gravar_novo(ctx, ColaboradorBeneficio(id_colaborador=id_, **d.model_dump()), F_BEN,
                        f"Vinculou o benefício '{b.nome}' a '{c.nome_completo}' desde {d.data_inicio:%d/%m/%Y}")
    return _vinculo_dict(ctx.sessao.get(ColaboradorBeneficio, dados["id_colaborador_beneficio"]), b, c.salario)


@router.post("/colaboradores/{id_}/beneficios/{id_vinculo}/encerrar")
def encerrar_beneficio(id_: int, id_vinculo: int, d: EncerrarIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    v = _filho(ctx, ColaboradorBeneficio, id_vinculo, id_, "Vínculo de benefício")
    if d.data_fim < v.data_inicio:
        raise ErroValidacao("A data de término não pode ser anterior à data de início.", campos={"data_fim": "Anterior ao início."})
    b = ctx.sessao.get(Beneficio, v.id_beneficio)
    gravar_alteracao(ctx, v, {"data_fim": d.data_fim}, F_BEN, f"Encerrou o benefício '{b.nome}' de '{c.nome_completo}' em {d.data_fim:%d/%m/%Y}")
    return _vinculo_dict(v, b, c.salario)


# ------------------------------------------------------------------------------- afastamentos
F_AFA = "Manter Afastamento/Licença"


def _checar_afastamento(ctx: Contexto, id_col: int, d: AfastamentoIn, ignorar: int | None = None) -> None:
    for o in ctx.sessao.scalars(select(Afastamento).where(Afastamento.id_colaborador == id_col)):
        if o.id_afastamento != ignorar and sobrepoe(d.data_inicio, d.data_fim, o.data_inicio, o.data_fim):
            fim = f"{o.data_fim:%d/%m/%Y}" if o.data_fim else "sem término"
            raise Conflito(f"O período coincide com outro afastamento ou férias do colaborador ({ROTULO_AFASTAMENTO.get(o.tipo, o.tipo)}, "
                           f"{o.data_inicio:%d/%m/%Y} a {fim}).", codigo="periodo_sobreposto",
                           campos={"data_inicio": "Período coincide com outro afastamento/férias."})


@router.get("/colaboradores/{id_}/afastamentos")
def listar_afastamentos(id_: int, ctx: Contexto = Depends(ANALISTA)):
    _colab(ctx, id_)
    q = select(Afastamento).where(Afastamento.id_colaborador == id_).order_by(Afastamento.data_inicio.desc())
    return [{**linha_para_dict(a), "tipo_rotulo": ROTULO_AFASTAMENTO.get(a.tipo, a.tipo)} for a in ctx.sessao.scalars(q)]


@router.post("/colaboradores/{id_}/afastamentos", status_code=201)
def criar_afastamento(id_: int, d: AfastamentoIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    _checar_afastamento(ctx, id_, d)
    return gravar_novo(ctx, Afastamento(id_colaborador=id_, **d.model_dump()), F_AFA,
                       f"Incluiu {ROTULO_AFASTAMENTO[d.tipo].lower()} de '{c.nome_completo}' a partir de {d.data_inicio:%d/%m/%Y}")


@router.put("/colaboradores/{id_}/afastamentos/{id_af}")
def alterar_afastamento(id_: int, id_af: int, d: AfastamentoIn, ctx: Contexto = Depends(ANALISTA)):
    a = _filho(ctx, Afastamento, id_af, id_, "Afastamento")
    _checar_afastamento(ctx, id_, d, ignorar=id_af)
    return gravar_alteracao(ctx, a, d.model_dump(), F_AFA, f"Alterou {ROTULO_AFASTAMENTO[d.tipo].lower()} (início {d.data_inicio:%d/%m/%Y})")


@router.post("/colaboradores/{id_}/afastamentos/{id_af}/encerrar")
def encerrar_afastamento(id_: int, id_af: int, d: EncerrarIn, ctx: Contexto = Depends(ANALISTA)):
    a = _filho(ctx, Afastamento, id_af, id_, "Afastamento")
    if d.data_fim < a.data_inicio:
        raise ErroValidacao("A data de término não pode ser anterior à data de início.", campos={"data_fim": "Anterior ao início."})
    _checar_afastamento(ctx, id_, AfastamentoIn(tipo=a.tipo, data_inicio=a.data_inicio, data_fim=d.data_fim), ignorar=id_af)
    return gravar_alteracao(ctx, a, {"data_fim": d.data_fim}, F_AFA, f"Encerrou o afastamento em {d.data_fim:%d/%m/%Y}")


@router.delete("/colaboradores/{id_}/afastamentos/{id_af}")
def excluir_afastamento(id_: int, id_af: int, ctx: Contexto = Depends(ANALISTA)):
    """A tabela não tem campo ``ativo``: o lançamento de afastamento incorreto é removido (e o log guarda o que existia)."""
    a = _filho(ctx, Afastamento, id_af, id_, "Afastamento")
    antes = linha_para_dict(a)
    ctx.sessao.delete(a)
    ctx.log_e_commit(F_AFA, f"Removeu {ROTULO_AFASTAMENTO.get(a.tipo, a.tipo).lower()} de {a.data_inicio:%d/%m/%Y}", antes, None)
    return {"excluido": True}


# ------------------------------------------------------------------------------- estabilidades
F_EST = "Manter Estabilidade Provisória"


@router.get("/colaboradores/{id_}/estabilidades")
def listar_estabilidades(id_: int, ctx: Contexto = Depends(ANALISTA)):
    _colab(ctx, id_)
    h = hoje()
    q = select(EstabilidadeProvisoria).where(EstabilidadeProvisoria.id_colaborador == id_).order_by(EstabilidadeProvisoria.data_inicio.desc())
    return [{**linha_para_dict(e), "status": "VIGENTE" if e.data_inicio <= h and (e.prazo_vigencia is None or e.prazo_vigencia >= h) else "ENCERRADA"}
            for e in ctx.sessao.scalars(q)]


@router.post("/colaboradores/{id_}/estabilidades", status_code=201)
def criar_estabilidade(id_: int, d: EstabilidadeIn, ctx: Contexto = Depends(ANALISTA)):
    c = _colab(ctx, id_)
    return gravar_novo(ctx, EstabilidadeProvisoria(id_colaborador=id_, **d.model_dump()), F_EST,
                       f"Incluiu estabilidade '{d.tipo}' de '{c.nome_completo}' até {d.prazo_vigencia:%d/%m/%Y}")


@router.put("/colaboradores/{id_}/estabilidades/{id_est}")
def alterar_estabilidade(id_: int, id_est: int, d: EstabilidadeIn, ctx: Contexto = Depends(ANALISTA)):
    e = _filho(ctx, EstabilidadeProvisoria, id_est, id_, "Estabilidade")
    return gravar_alteracao(ctx, e, d.model_dump(), F_EST, f"Alterou a estabilidade '{d.tipo}'")


@router.post("/colaboradores/{id_}/estabilidades/{id_est}/encerrar")
def encerrar_estabilidade(id_: int, id_est: int, ctx: Contexto = Depends(ANALISTA)):
    e = _filho(ctx, EstabilidadeProvisoria, id_est, id_, "Estabilidade")
    novo_fim = min(hoje(), e.prazo_vigencia) if e.prazo_vigencia else hoje()
    if novo_fim < e.data_inicio:
        novo_fim = e.data_inicio
    return gravar_alteracao(ctx, e, {"prazo_vigencia": novo_fim}, F_EST, f"Encerrou a estabilidade '{e.tipo}' em {novo_fim:%d/%m/%Y}")
