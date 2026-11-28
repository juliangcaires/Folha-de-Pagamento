import { describe, expect, it } from "vitest";
import { competenciaCurta, competenciaLonga, dataBR, dataHoraBR, diasEntre, moeda, numero, somarDias } from "./formatar";
import { apenasDigitos, cnpjValido, cpfOculto, cpfValido, mascaraCnpj, mascaraCpf, mascaraTelefone } from "./mascaras";

// toLocaleString usa espaço comum ou não separável conforme o ambiente: normalizamos.
const n = (s: string) => s.replace(/ /g, " ");

describe("moeda e números", () => {
  it("formata em reais", () => {
    expect(n(moeda(1234.5))).toBe("R$ 1.234,50");
    expect(n(moeda("5409.09"))).toBe("R$ 5.409,09");
    expect(n(moeda(0))).toBe("R$ 0,00");
    expect(n(moeda(-10))).toBe("-R$ 10,00");
  });
  it("trata vazio", () => {
    expect(moeda(null)).toBe("—");
    expect(moeda(undefined)).toBe("—");
    expect(moeda("abc")).toBe("—");
  });
  it("número sem símbolo", () => expect(n(numero(1234.5))).toBe("1.234,50"));
});

describe("datas e competência", () => {
  it("dd/mm/aaaa", () => {
    expect(dataBR("2026-11-05")).toBe("05/11/2026");
    expect(dataBR(null)).toBe("—");
    expect(dataHoraBR("2026-11-05T09:18:00")).toBe("05/11/2026 às 09:18");
  });
  it("competência em Nov/2026", () => {
    expect(competenciaCurta("11/2026")).toBe("Nov/2026");
    expect(competenciaCurta("01/2027")).toBe("Jan/2027");
    expect(competenciaLonga("11/2026")).toBe("Novembro / 2026");
  });
  it("aritmética de dias sem fuso", () => {
    expect(somarDias("2026-12-31", 1)).toBe("2027-01-01");
    expect(diasEntre("2026-12-15", "2027-01-03")).toBe(20);
  });
});

describe("máscaras e validação", () => {
  it("CPF", () => {
    expect(mascaraCpf("52998224725")).toBe("529.982.247-25");
    expect(mascaraCpf("5299")).toBe("529.9");
    expect(cpfValido("529.982.247-25")).toBe(true);
    expect(cpfValido("111.111.111-11")).toBe(false);
    expect(cpfOculto("52998224725")).toBe("***.982.247-**");
  });
  it("CNPJ", () => {
    expect(mascaraCnpj("11222333000181")).toBe("11.222.333/0001-81");
    expect(cnpjValido("11.222.333/0001-81")).toBe(true);
    expect(cnpjValido("11.222.333/0001-80")).toBe(false);
  });
  it("telefone e dígitos", () => {
    expect(mascaraTelefone("11987654321")).toBe("(11) 98765-4321");
    expect(mascaraTelefone("1133334444")).toBe("(11) 3333-4444");
    expect(apenasDigitos("(11) 98765-4321")).toBe("11987654321");
  });
});
