import json
from pathlib import Path
from typing import Any

import duckdb

from analyste_scrutin.data.features import referentiel, texte_cle

TABLES = {
    "scrutins": "an/scrutins.parquet",
    "deputes": "an/deputes.parquet",
    "mandats": "an/mandats_groupe.parquet",
    "mises_au_point_an": "an/mises_au_point.parquet",
    "labels": "processed/labels.parquet",
    "surprises": "processed/surprises.parquet",
}
LONGUEUR_TITRE = 160


class Outils:
    """Outils de lecture de l'agent : DuckDB sur les Parquet, sorties JSON compactes."""

    def __init__(self, racine: Path = Path("data")) -> None:
        self.con = duckdb.connect()
        for nom, chemin in TABLES.items():
            self.con.execute(
                f"CREATE VIEW {nom} AS SELECT * FROM read_parquet('{racine / chemin}')"
            )
        self.con.register("blocs", referentiel("blocs.csv"))
        titres = self.con.execute("SELECT scrutin_uid, titre, dossier_ref FROM scrutins").df()
        # Même texte : titre du projet ou de la proposition de loi, sinon le dossier législatif
        titres["texte"] = texte_cle(titres["titre"]).fillna(titres["dossier_ref"])
        self.con.register("textes", titres[["scrutin_uid", "texte"]])

    def _lignes(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        # Via JSON : NaN -> null et types numpy -> types Python, prêts pour l'appel d'outil
        lignes: list[dict[str, Any]] = json.loads(
            self.con.execute(sql, params).df().to_json(orient="records", force_ascii=False)
        )
        return lignes

    def _scrutin_existe(self, scrutin_uid: str) -> bool:
        sql = "SELECT count(*) FROM scrutins WHERE scrutin_uid = ?"
        return bool(self.con.execute(sql, [scrutin_uid]).fetchone()[0])  # type: ignore[index]

    def surprises(self, scrutin_uid: str, n: int = 10) -> dict[str, Any]:
        if not self._scrutin_existe(scrutin_uid):
            return {"erreur": f"scrutin inconnu : {scrutin_uid}"}
        votes = self._lignes(
            """
            SELECT d.civ || ' ' || d.prenom || ' ' || d.nom AS depute,
                   s.depute_id, b.sigle AS groupe, s.groupe_ref,
                   s.vote, s.position_groupe, round(s.p_dissidence::DOUBLE, 3) AS p_dissidence,
                   round(s.surprise::DOUBLE, 2) AS surprise, s.sens, s.mise_au_point
            FROM surprises s
            LEFT JOIN deputes d ON d.id = s.depute_id
            LEFT JOIN blocs b USING (groupe_ref, legislature)
            WHERE s.scrutin_uid = ? ORDER BY s.rang_scrutin LIMIT ?
            """,
            [scrutin_uid, n],
        )
        if not votes:
            return {"erreur": "scrutin non noté (avant 2023, ou aucun vote étiquetable)"}
        groupes = self._lignes(
            """
            SELECT b.sigle AS groupe, s.groupe_ref, count(*) AS votants,
                   sum(s.dissident)::INT AS dissidents_observes,
                   round(sum(s.p_dissidence::DOUBLE), 1) AS dissidents_attendus,
                   round(sum(s.surprise::DOUBLE), 1) AS surprise_totale
            FROM surprises s LEFT JOIN blocs b USING (groupe_ref, legislature)
            WHERE s.scrutin_uid = ? GROUP BY ALL ORDER BY surprise_totale DESC
            """,
            [scrutin_uid],
        )
        return {"scrutin_uid": scrutin_uid, "votes_les_plus_surprenants": votes, "groupes": groupes}

    def scrutin(self, scrutin_uid: str) -> dict[str, Any]:
        infos = self._lignes(
            f"""
            SELECT scrutin_uid, legislature, numero, strftime(date_scrutin, '%Y-%m-%d') AS date,
                   left(titre, {LONGUEUR_TITRE}) AS titre, libelle_type_vote AS type_vote,
                   sort_code AS sort, demandeur,
                   pour::INT AS pour, contre::INT AS contre, abstentions::INT AS abstentions
            FROM scrutins WHERE scrutin_uid = ?
            """,
            [scrutin_uid],
        )
        if not infos:
            return {"erreur": f"scrutin inconnu : {scrutin_uid}"}
        positions = self._lignes(
            """
            SELECT b.sigle AS groupe, l.groupe_ref, b.bloc,
                   any_value(l.position_groupe) AS position,
                   round(any_value(l.part_majoritaire), 2) AS part_majoritaire,
                   sum((l.vote = 'pour')::INT)::INT AS pour,
                   sum((l.vote = 'contre')::INT)::INT AS contre,
                   sum((l.vote = 'abstention')::INT)::INT AS abstention
            FROM labels l LEFT JOIN blocs b USING (groupe_ref, legislature)
            WHERE l.scrutin_uid = ? GROUP BY ALL ORDER BY b.bloc, groupe
            """,
            [scrutin_uid],
        )
        return infos[0] | {"positions_des_groupes": positions}

    def historique_depute(self, depute_id: str, jusqu_au: str | None = None) -> dict[str, Any]:
        identite = self._lignes(
            "SELECT id AS depute_id, civ, prenom, nom FROM deputes WHERE id = ?", [depute_id]
        )
        if not identite:
            return {"erreur": f"député inconnu : {depute_id}"}
        fin = jusqu_au or "2100-01-01"
        groupes = self._lignes(
            """
            SELECT b.sigle AS groupe, m.groupe_ref, strftime(m.date_debut, '%Y-%m-%d') AS debut,
                   strftime(m.date_fin, '%Y-%m-%d') AS fin
            FROM mandats m LEFT JOIN blocs b USING (groupe_ref, legislature)
            WHERE m.depute_id = ? AND m.date_debut < ?::DATE ORDER BY m.date_debut
            """,
            [depute_id, fin],
        )
        bilan = self._lignes(
            """
            SELECT count(*) AS votes_etiquetes, sum(dissident)::INT AS dissidences,
                   round(avg(dissident), 3) AS taux_dissidence,
                   round(avg(dissident) FILTER (
                       WHERE date_scrutin >= ?::DATE - INTERVAL 180 DAY), 3) AS taux_dissidence_180j
            FROM labels WHERE depute_id = ? AND NOT exclu AND date_scrutin < ?::DATE
            """,
            [fin, depute_id, fin],
        )[0]
        dernieres = self._lignes(
            f"""
            SELECT strftime(l.date_scrutin, '%Y-%m-%d') AS date, l.scrutin_uid,
                   left(s.titre, {LONGUEUR_TITRE}) AS titre, l.vote, l.position_groupe
            FROM labels l JOIN scrutins s USING (scrutin_uid)
            WHERE l.depute_id = ? AND l.dissident = 1 AND NOT l.exclu AND l.date_scrutin < ?::DATE
            ORDER BY l.date_scrutin DESC LIMIT 5
            """,
            [depute_id, fin],
        )
        return identite[0] | {"groupes": groupes, **bilan, "dernieres_dissidences": dernieres}

    def mises_au_point(self, scrutin_uid: str) -> dict[str, Any]:
        lignes = self._lignes(
            """
            SELECT d.civ || ' ' || d.prenom || ' ' || d.nom AS depute,
                   m.acteur_ref AS depute_id, b.sigle AS groupe,
                   l.vote AS vote_enregistre, m.position AS position_voulue,
                   l.position_groupe, m.dysfonctionnement
            FROM mises_au_point_an m
            LEFT JOIN deputes d ON d.id = m.acteur_ref
            LEFT JOIN labels l ON l.scrutin_uid = m.scrutin_uid AND l.depute_id = m.acteur_ref
            LEFT JOIN blocs b ON b.groupe_ref = l.groupe_ref AND b.legislature = l.legislature
            WHERE m.scrutin_uid = ? ORDER BY groupe, d.prenom, d.nom
            """,
            [scrutin_uid],
        )
        return {"scrutin_uid": scrutin_uid, "mises_au_point": lignes}

    def votes_similaires(self, scrutin_uid: str, n: int = 5) -> dict[str, Any]:
        texte = self.con.execute(
            "SELECT texte FROM textes WHERE scrutin_uid = ?", [scrutin_uid]
        ).fetchone()
        if not texte or texte[0] is None:
            return {"erreur": "aucun texte législatif identifié pour ce scrutin"}
        autres = self._lignes(
            f"""
            WITH ref AS (SELECT date_scrutin FROM scrutins WHERE scrutin_uid = ?)
            SELECT s.scrutin_uid, strftime(s.date_scrutin, '%Y-%m-%d') AS date,
                   left(s.titre, {LONGUEUR_TITRE}) AS titre, s.sort_code AS sort,
                   (SELECT sum(dissident)::INT FROM labels l
                    WHERE l.scrutin_uid = s.scrutin_uid AND NOT l.exclu) AS dissidents
            FROM scrutins s JOIN textes t USING (scrutin_uid), ref
            WHERE t.texte = ? AND s.scrutin_uid <> ?
            ORDER BY abs(date_diff('day', s.date_scrutin, ref.date_scrutin)) LIMIT ?
            """,
            [scrutin_uid, texte[0], scrutin_uid, n],
        )
        # Les députés les plus surprenants ont-ils déjà rompu sur ce même texte ?
        recidive = self._lignes(
            """
            WITH top AS (
                SELECT depute_id FROM surprises
                WHERE scrutin_uid = ? AND sens = 'dissidence' ORDER BY rang_scrutin LIMIT 5
            )
            SELECT d.civ || ' ' || d.prenom || ' ' || d.nom AS depute,
                   top.depute_id,
                   count(l.scrutin_uid) AS votes_sur_le_texte,
                   coalesce(sum(l.dissident), 0)::INT AS dissidences_sur_le_texte
            FROM top LEFT JOIN deputes d ON d.id = top.depute_id
            LEFT JOIN (labels l JOIN textes t USING (scrutin_uid))
                   ON l.depute_id = top.depute_id AND t.texte = ? AND l.scrutin_uid <> ?
                  AND NOT l.exclu
            GROUP BY ALL ORDER BY dissidences_sur_le_texte DESC
            """,
            [scrutin_uid, texte[0], scrutin_uid],
        )
        return {
            "texte": texte[0],
            "autres_scrutins_du_texte": autres,
            "dissidents_surprenants_sur_le_texte": recidive,
        }

    def cohesion_groupe(self, groupe_ref: str, scrutin_uid: str) -> dict[str, Any]:
        # Indice d'accord de Hix-Noury-Roland : 1 = unanime, 0 = partagé en trois parts égales
        lignes = self._lignes(
            """
            WITH ref AS (SELECT date_scrutin FROM scrutins WHERE scrutin_uid = ?),
            par_scrutin AS (
                SELECT scrutin_uid, any_value(date_scrutin) AS date_scrutin,
                       1.5 * any_value(part_majoritaire) - 0.5 AS indice_accord,
                       sum(dissident) FILTER (WHERE NOT exclu) AS dissidents
                FROM labels WHERE groupe_ref = ? GROUP BY scrutin_uid
            )
            SELECT round(max(indice_accord) FILTER (WHERE p.scrutin_uid = ?), 3) AS indice_accord,
                   max(dissidents) FILTER (WHERE p.scrutin_uid = ?)::INT AS dissidents,
                   round(avg(indice_accord) FILTER (
                       WHERE p.date_scrutin < ref.date_scrutin
                         AND p.date_scrutin >= ref.date_scrutin - INTERVAL 90 DAY), 3)
                       AS indice_accord_moyen_90j,
                   count(*) FILTER (
                       WHERE p.date_scrutin < ref.date_scrutin
                         AND p.date_scrutin >= ref.date_scrutin - INTERVAL 90 DAY)
                       AS scrutins_90j
            FROM par_scrutin p, ref
            """,
            [scrutin_uid, groupe_ref, scrutin_uid, scrutin_uid],
        )
        dissidents = self._lignes(
            """
            SELECT d.civ || ' ' || d.prenom || ' ' || d.nom AS depute,
                   l.depute_id, l.vote, l.mise_au_point
            FROM labels l LEFT JOIN deputes d ON d.id = l.depute_id
            WHERE l.scrutin_uid = ? AND l.groupe_ref = ? AND l.dissident = 1 AND NOT l.exclu
            ORDER BY d.prenom, d.nom
            """,
            [scrutin_uid, groupe_ref],
        )
        sigle = self._lignes("SELECT DISTINCT sigle FROM blocs WHERE groupe_ref = ?", [groupe_ref])
        return {
            "groupe": sigle[0]["sigle"] if sigle else None,
            "groupe_ref": groupe_ref,
            "scrutin_uid": scrutin_uid,
            **lignes[0],
            "liste_des_dissidents": dissidents,
        }
