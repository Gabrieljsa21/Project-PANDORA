# -*- coding: utf-8 -*-
"""Recalcula o Nível de Progressão de contas infladas pelo piso antigo de
1 XP por nível (2026-12-06, PANDORA 0.3.6; pedido do usuário: "Recalcular").

Nível novo = 1 + XP total do ledger (`colecao_xp_progressao_ledger`, que
existe desde 2026-09-07) dividido pelo XP por nível da regra atual
(`db.xp_necessario_nivel`); o resto vira o XP do nível. Lê e grava na mesma
transação (`BEGIN IMMEDIATE`), então um crédito de XP do bot no meio não se
perde. Faz cópia do banco antes, em `data/backups/`.

Uso (da RAIZ do repo):
    python scripts/recalcular_nivel_progressao_2026-12-06.py [--aplicar] <user_id> [<user_id> ...]
Sem `--aplicar`, só mostra o que mudaria."""
import os
import sys

from pandora import db

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASTA_BACKUP = os.path.join(os.path.dirname(db.CAMINHO_BANCO), "backups")
BACKUP = os.path.join(PASTA_BACKUP, "pandora_backup_pre_recalcular_nivel_2026-12-06.db")


def main():
    argumentos = sys.argv[1:]
    aplicar = "--aplicar" in argumentos
    ids = [a for a in argumentos if a != "--aplicar"]
    if not ids or not all(i.isdigit() for i in ids):
        print(__doc__)
        sys.exit(1)

    if aplicar:
        os.makedirs(PASTA_BACKUP, exist_ok=True)
        db.copia_de_seguranca(BACKUP)
        print(f"Backup: {BACKUP}")

    with db.conexao() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for user_id in ids:
            linha = conn.execute(
                "SELECT guild_id, nivel, xp FROM colecao_progressao WHERE user_id = ?", (user_id,)
            ).fetchone()
            if not linha:
                print(f"...{user_id[-4:]}: sem progressão, ignorada")
                continue
            guild_id = linha["guild_id"]
            total = conn.execute(
                "SELECT COALESCE(SUM(quantidade), 0) FROM colecao_xp_progressao_ledger "
                "WHERE guild_id = ? AND user_id = ?",
                (guild_id, user_id),
            ).fetchone()[0]
            necessario = db.xp_necessario_nivel(linha["nivel"], guild_id, user_id)
            niveis, xp = divmod(total, necessario)
            nivel = 1 + niveis
            print(f"...{user_id[-4:]}: nível {linha['nivel']} -> {nivel} (XP {linha['xp']} -> {xp}; "
                  f"ledger {total}, {necessario} por nível)")
            if aplicar:
                conn.execute(
                    "UPDATE colecao_progressao SET nivel = ?, xp = ? WHERE guild_id = ? AND user_id = ?",
                    (nivel, xp, guild_id, user_id),
                )
        if not aplicar:
            conn.rollback()
            print("Ensaio: nada gravado. Rode com --aplicar para gravar.")


if __name__ == "__main__":
    main()
