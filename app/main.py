# app/main.py
# Rôle : point d'entrée de l'API FastAPI avec les 5 endpoints REST majeurs.

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

# On importe notre fonction de connexion depuis app/database.py
from app.database import get_connection

# Création de l'application web FastAPI
app = FastAPI(
    title="API Made in Cameroun",
    description="Sprint 1 — 5 endpoints REST majeurs (FastAPI + PostgreSQL)",
    version="1.0.0",
)


# ============================================================================
# MODÈLES PYDANTIC (décrivent le JSON attendu dans les requêtes POST)
# ============================================================================

class LabelProduitCreate(BaseModel):
    """Données envoyées pour demander/attribuer un label à un produit."""
    label_id: int
    justificatif_url: Optional[str] = None
    commentaire_audit: Optional[str] = None


class CommandeGroupeeCreate(BaseModel):
    """Données envoyées pour ouvrir une nouvelle commande groupée."""
    code_reference: str = Field(..., examples=["CG-EN-DLA-002"])
    terroir_origine_id: UUID
    ville_destination: str = Field(..., examples=["Douala"])
    poids_cible_kg: float = Field(..., gt=0, examples=[100.0])  # gt=0 : strictement positif
    cout_transport_total_estime: float = Field(..., ge=0, examples=[35000.0])  # ge=0 : >= 0
    date_cloture: datetime


class ParticipationItemCreate(BaseModel):
    """Données envoyées pour ajouter un produit/quantité dans une commande groupée."""
    acheteur_id: UUID
    produit_id: UUID
    quantite: int = Field(..., gt=0, examples=[5])


# ============================================================================
# ENDPOINT 1 : GET /terroirs
# ============================================================================

@app.get("/terroirs", tags=["Terroirs"])
def lister_terroirs(
    region_id: Optional[int] = Query(None, description="Filtre optionnel par ID de région"),
    q: Optional[str] = Query(None, description="Filtre optionnel par mot-clé (nom ou spécialité)"),
):
    """Retourne la liste des terroirs avec leur région (filtrable par région ou mot-clé)."""
    conditions = []
    params = []  # Liste des valeurs injectées en sécurité dans SQL (%s)

    if region_id is not None:
        conditions.append("t.region_id = %s")
        params.append(region_id)

    if q:
        conditions.append("(t.nom ILIKE %s OR t.specialites_resume ILIKE %s)")
        motif = f"%{q}%"
        params.extend([motif, motif])

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    sql = f"""
        SELECT
            t.id, t.nom, t.slug, t.description, t.specialites_resume,
            t.latitude, t.longitude,
            r.id AS region_id, r.code AS region_code, r.nom AS region_nom
        FROM terroirs t
        JOIN regions r ON r.id = t.region_id
        {where_clause}
        ORDER BY r.nom, t.nom;
    """

    # with ouvre la connexion/curseur et les ferme automatiquement à la fin
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    return {"count": len(rows), "data": rows}


# ============================================================================
# ENDPOINT 2 : GET /produits
# ============================================================================

@app.get("/produits", tags=["Produits"])
def rechercher_produits(
    region_id: Optional[int] = Query(None),
    terroir_id: Optional[UUID] = Query(None),
    categorie_id: Optional[int] = Query(None),
    filiere: Optional[str] = Query(None, description="ARTISANAL ou AGRO_INDUSTRIEL"),
    prix_max: Optional[float] = Query(None, gt=0),
    q: Optional[str] = Query(None, description="Mot-clé sur le nom ou la description"),
):
    """Recherche multicritère des produits actifs."""
    conditions = ["p.est_actif = TRUE"]
    params = []

    if region_id is not None:
        conditions.append("t.region_id = %s")
        params.append(region_id)
    if terroir_id is not None:
        conditions.append("p.terroir_id = %s")
        params.append(str(terroir_id))
    if categorie_id is not None:
        conditions.append("p.categorie_id = %s")
        params.append(categorie_id)
    if filiere:
        conditions.append("p.filiere = %s")
        params.append(filiere.upper())
    if prix_max is not None:
        conditions.append("p.prix_unitaire <= %s")
        params.append(prix_max)
    if q:
        conditions.append("(p.nom ILIKE %s OR p.description ILIKE %s)")
        motif = f"%{q}%"
        params.extend([motif, motif])

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT
            p.id, p.nom, p.slug, p.filiere, p.prix_unitaire, p.devise,
            p.unite_mesure, p.poids_kg, p.stock_disponible,
            t.id AS terroir_id, t.nom AS terroir_nom,
            r.nom AS region_nom, c.nom AS categorie_nom
        FROM produits p
        JOIN terroirs t ON t.id = p.terroir_id
        JOIN regions r ON r.id = t.region_id
        JOIN categories_produits c ON c.id = p.categorie_id
        WHERE {where_clause}
        ORDER BY p.created_at DESC;
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    return {"count": len(rows), "data": rows}


# ============================================================================
# ENDPOINT 3 : POST /produits/{produit_id}/labels
# ============================================================================

@app.post(
    "/produits/{produit_id}/labels",
    status_code=status.HTTP_201_CREATED,
    tags=["Labels"],
)
def attribuer_label(produit_id: UUID, payload: LabelProduitCreate):
    """Associe (ou met à jour) un label de conformité sur un produit."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Vérifie que le produit existe (sinon 404)
            cur.execute("SELECT id FROM produits WHERE id = %s;", (str(produit_id),))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Produit introuvable")

            # Vérifie que le label existe (sinon 404)
            cur.execute("SELECT id FROM labels_conformite WHERE id = %s;", (payload.label_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Label de conformité introuvable")

            # Insère la demande ; si le couple (produit, label) existe déjà, met à jour les infos
            cur.execute(
                """
                INSERT INTO produit_labels (
                    produit_id, label_id, statut, justificatif_url, commentaire_audit
                )
                VALUES (%s, %s, 'EN_ATTENTE', %s, %s)
                ON CONFLICT (produit_id, label_id) DO UPDATE
                SET justificatif_url = EXCLUDED.justificatif_url,
                    commentaire_audit = EXCLUDED.commentaire_audit
                RETURNING id, produit_id, label_id, statut, date_demande;
                """,
                (
                    str(produit_id),
                    payload.label_id,
                    payload.justificatif_url,
                    payload.commentaire_audit,
                ),
            )
            result = cur.fetchone()
            conn.commit()  # Valide l'écriture dans PostgreSQL

    return result


# ============================================================================
# ENDPOINT 4 : POST /commandes-groupees
# ============================================================================

@app.post(
    "/commandes-groupees",
    status_code=status.HTTP_201_CREATED,
    tags=["Commandes Groupées"],
)
def creer_commande_groupee(payload: CommandeGroupeeCreate):
    """Crée une nouvelle commande groupée vers une ville de destination."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM terroirs WHERE id = %s;",
                (str(payload.terroir_origine_id),),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Terroir d'origine introuvable")

            try:
                cur.execute(
                    """
                    INSERT INTO commandes_groupees (
                        code_reference, terroir_origine_id, ville_destination,
                        poids_cible_kg, cout_transport_total_estime, date_cloture
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        payload.code_reference,
                        str(payload.terroir_origine_id),
                        payload.ville_destination,
                        payload.poids_cible_kg,
                        payload.cout_transport_total_estime,
                        payload.date_cloture,
                    ),
                )
                result = cur.fetchone()
                conn.commit()
            except Exception as exc:
                conn.rollback()  # Annule la transaction si SQL échoue (ex. doublon de code)
                raise HTTPException(status_code=400, detail=f"Création impossible : {exc}")

    return result


# ============================================================================
# ENDPOINT 5 : POST /commandes-groupees/{commande_id}/items
# ============================================================================

@app.post(
    "/commandes-groupees/{commande_id}/items",
    status_code=status.HTTP_201_CREATED,
    tags=["Commandes Groupées"],
)
def ajouter_participation(commande_id: UUID, payload: ParticipationItemCreate):
    """Ajoute une participation à une commande groupée et recalcule son poids cumulé."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Vérifier la commande groupée
            cur.execute(
                """
                SELECT id, statut, poids_cible_kg, poids_actuel_kg, cout_transport_total_estime
                FROM commandes_groupees
                WHERE id = %s;
                """,
                (str(commande_id),),
            )
            cmd = cur.fetchone()
            if not cmd:
                raise HTTPException(status_code=404, detail="Commande groupée introuvable")
            if cmd["statut"] not in ("OUVERTE", "SEUIL_ATTEINT"):
                raise HTTPException(status_code=400, detail="Commande fermée aux participations")

            # 2. Vérifier le produit et son stock
            cur.execute(
                "SELECT id, prix_unitaire, poids_kg, stock_disponible FROM produits WHERE id = %s;",
                (str(payload.produit_id),),
            )
            produit = cur.fetchone()
            if not produit:
                raise HTTPException(status_code=404, detail="Produit introuvable")
            if produit["stock_disponible"] < payload.quantite:
                raise HTTPException(status_code=400, detail="Stock insuffisant")

            # 3. Calculs métier : poids de la ligne, nouveau poids total, part transport estimée
            poids_ligne = float(produit["poids_kg"]) * payload.quantite
            nouveau_poids = float(cmd["poids_actuel_kg"]) + poids_ligne
            part_transport = (
                (poids_ligne / float(cmd["poids_cible_kg"]))
                * float(cmd["cout_transport_total_estime"])
            )

            # 4. Enregistrer la participation
            cur.execute(
                """
                INSERT INTO participations_commande_groupee (
                    commande_groupee_id, acheteur_id, produit_id,
                    quantite, prix_unitaire_fige, poids_total_kg, part_transport_estimee
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *;
                """,
                (
                    str(commande_id),
                    str(payload.acheteur_id),
                    str(payload.produit_id),
                    payload.quantite,
                    produit["prix_unitaire"],
                    poids_ligne,
                    round(part_transport, 2),
                ),
            )
            participation = cur.fetchone()

            # 5. Mettre à jour le poids et le statut de la commande groupée
            nouveau_statut = (
                "SEUIL_ATTEINT"
                if nouveau_poids >= float(cmd["poids_cible_kg"])
                else cmd["statut"]
            )
            cur.execute(
                """
                UPDATE commandes_groupees
                SET poids_actuel_kg = %s, statut = %s, updated_at = NOW()
                WHERE id = %s;
                """,
                (nouveau_poids, nouveau_statut, str(commande_id)),
            )

            conn.commit()

    return {
        "participation": participation,
        "nouveau_poids_commande_kg": nouveau_poids,
        "statut_commande": nouveau_statut,
    }