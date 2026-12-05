# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Revisore di sicurezza, giro di fine 0.5, parte 1 (permessi e dati che escono). Ogni test mostra un difetto
trovato oggi, come "difetto atteso": quando il difetto viene corretto il test passa e xfail strict lo segnala."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from plane.atlante.home import home_payload
from plane.atlante.models import Client, PartDone, PhaseEntry, ProjectClient, ProjectRole
from plane.atlante.sfera import can_see
from plane.atlante.tests.conftest import ADMIN, GUEST, MEMBER, logged_in, make_issue, make_project
from plane.db.models import Issue, ProjectMember

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.mark.django_db
def test_fine05_sicurezza_permessi_membro_si_nomina_project_manager(team):
    # Plane fa amministratore del progetto chi lo crea: qui il membro ha il suo progetto, con nessun cliente.
    project, _ = make_project(team.ws, "MIO", [(team.membro, ADMIN)])
    altro_cliente = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF")
    membro = logged_in(team.membro)
    nominato = membro.put(
        f"{team.base}/projects/{project.id}/ruoli/",
        {"role": "project_manager", "member_ids": [str(team.membro.id)]},
        format="json",
    )
    # Correzione consigliata dal revisore: chi amministra il progetto non si mette da solo nel ruolo.
    assert nominato.status_code == 403
    assert not ProjectRole.objects.filter(project=project, member=team.membro).exists()
    assert not can_see(team.ws, team.membro)
    # Anche project manager di un progetto senza quel cliente (messo da un amministratore), il logo di Alfa no.
    ProjectRole.objects.create(project=project, role="project_manager", member=team.membro)
    caricato = membro.put(
        f"{team.base}/clients/{altro_cliente.id}/immagini/logo/",
        {"file": SimpleUploadedFile("logo.png", PNG, content_type="image/png")},
        format="multipart",
    )
    # Logo e simbolo: amministratore, project manager e referente interno. Non chi si è dato il ruolo da solo.
    assert caricato.status_code == 403


@pytest.mark.django_db
def test_fine05_il_project_manager_di_un_progetto_del_cliente_cambia_il_logo(team):
    # Chi può ancora: il project manager di un progetto di quel cliente, messo da un amministratore.
    project, _ = make_project(team.ws, "ALF", [(team.membro, MEMBER), (team.admin, ADMIN)])
    alfa = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF")
    ProjectClient.objects.create(project=project, client=alfa, workspace=team.ws)
    messo = logged_in(team.admin).put(
        f"{team.base}/projects/{project.id}/ruoli/",
        {"role": "project_manager", "member_ids": [str(team.membro.id)]},
        format="json",
    )
    assert messo.status_code == 200
    caricato = logged_in(team.membro).put(
        f"{team.base}/clients/{alfa.id}/immagini/logo/",
        {"file": SimpleUploadedFile("logo.png", PNG, content_type="image/png")},
        format="multipart",
    )
    assert caricato.status_code == 200, caricato.content
    # Chi è già project manager di Alfa può mettersi anche in un altro progetto di Alfa: non guadagna niente.
    altro, _ = make_project(team.ws, "ALT", [(team.membro, ADMIN)])
    ProjectClient.objects.create(project=altro, client=alfa, workspace=team.ws)
    di_nuovo = logged_in(team.membro).put(
        f"{team.base}/projects/{altro.id}/ruoli/",
        {"role": "project_manager", "member_ids": [str(team.membro.id)]},
        format="json",
    )
    assert di_nuovo.status_code == 200
    # Ma non in un progetto suo collegato a un altro cliente (secondo revisore del giro): avrebbe il logo di Beta.
    beta = Client.objects.create(workspace=team.ws, name="Beta Vini", code="BET")
    suo, _ = make_project(team.ws, "SUO", [(team.membro, ADMIN)])
    ProjectClient.objects.create(project=suo, client=beta, workspace=team.ws)
    rifiutato = logged_in(team.membro).put(
        f"{team.base}/projects/{suo.id}/ruoli/",
        {"role": "project_manager", "member_ids": [str(team.membro.id)]},
        format="json",
    )
    assert rifiutato.status_code == 403
    logo_beta = logged_in(team.membro).put(
        f"{team.base}/clients/{beta.id}/immagini/logo/",
        {"file": SimpleUploadedFile("logo.png", PNG, content_type="image/png")},
        format="multipart",
    )
    assert logo_beta.status_code == 403


@pytest.mark.django_db
def test_fine05_sicurezza_permessi_pm_tolto_vede_ancora_la_sfera(team, video):
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.virginia)
    assert can_see(team.ws, video.virginia)
    ProjectMember.objects.filter(project=video.project, member=video.virginia).update(is_active=False)
    assert not can_see(team.ws, video.virginia)


@pytest.mark.django_db
def test_fine05_sicurezza_permessi_account_tolto_vede_stato_progetti(team, video):
    ProjectMember.objects.filter(project=video.project, member=video.davide).update(is_active=False)
    payload = home_payload(team.ws, video.davide)
    righe = payload["stato_progetti"] or []
    assert str(video.project.id) not in {riga["project_id"] for riga in righe}


@pytest.mark.django_db
def test_fine05_stato_dei_progetti_conta_solo_le_task_che_l_account_vede(team, video):
    # Davide, Account del progetto, rimesso come ospite che vede solo le sue task: i numeri non le contano.
    ProjectMember.objects.filter(project=video.project, member=video.davide).update(role=GUEST)
    altrui = make_issue(video.project, video.states["da_girare"], name="Task di un altro")
    oggi = timezone.localdate()
    PhaseEntry.objects.create(issue=altrui, state=video.states["da_girare"], phase="da_girare", deadline=oggi)
    # Da ospite non è più l'Account del progetto (secondo revisore del giro): il progetto non c'è proprio.
    righe = home_payload(team.ws, video.davide, oggi)["stato_progetti"] or []
    assert str(video.project.id) not in {riga["project_id"] for riga in righe}


@pytest.mark.django_db
def test_fine05_sicurezza_permessi_conto_fatte_di_un_altro(team):
    project, states = make_project(team.ws, "RIS", [(team.membro, MEMBER)])
    issue = make_issue(project, states["completed"], name="Lavoro riservato")
    PartDone.objects.create(
        issue=issue, member=team.membro, phase="montaggio", from_state=states["started"], to_state=states["completed"]
    )
    assert PartDone.objects.filter(created_at__lte=timezone.now()).count() == 1
    # L'ospite dello spazio di lavoro non è nel progetto: non vede la task, quindi nemmeno il suo conto.
    risposta = logged_in(team.ospite).get(f"{team.base}/il-tuo-lavoro/{team.membro.id}/")
    assert risposta.status_code == 200
    assert risposta.json()["rows"] == [] and risposta.json()["done"]["rows"] == []
    assert risposta.json()["done"]["count"] == 0


@pytest.mark.django_db
def test_fine05_sicurezza_permessi_ospite_legge_cliente_di_task_non_sua(team, video):
    cliente = Client.objects.create(workspace=team.ws, name="Delta Vini", code="DLT")
    ProjectClient.objects.create(project=video.project, client=cliente, workspace=team.ws)
    altrui = make_issue(video.project, video.states["da_girare"], name="Task di un altro")
    assert not video.project.guest_view_all_features
    risposta = logged_in(team.ospite).get(f"{video.atlante}/issues/{altrui.id}/client/")
    # Come la scheda della task di Plane: per l'ospite che vede solo le sue task questa non esiste.
    assert risposta.status_code in (403, 404)
    # La stessa risposta di una task che non esiste: niente da capire con gli id inventati.
    inventata = logged_in(team.ospite).get(f"{video.atlante}/issues/00000000-0000-4000-8000-000000000000/client/")
    assert risposta.status_code == inventata.status_code == 404
    # La sua task invece sì.
    sua = make_issue(video.project, video.states["da_girare"], name="Task dell'ospite")
    Issue.objects.filter(pk=sua.pk).update(created_by=team.ospite)
    assert logged_in(team.ospite).get(f"{video.atlante}/issues/{sua.id}/client/").status_code == 200


@pytest.mark.django_db
def test_fine05_chi_diventa_ospite_o_rientra_non_ha_i_ruoli_di_prima(team, video):
    # Secondo revisore di sicurezza del giro, punto basso 2.
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.virginia)
    assert can_see(team.ws, video.virginia)
    # Declassata a ospite nel progetto: i ruoli non contano e si tolgono.
    member = ProjectMember.objects.get(project=video.project, member=video.virginia)
    member.role = GUEST
    member.save()
    assert not can_see(team.ws, video.virginia)
    assert not ProjectRole.objects.filter(project=video.project, member=video.virginia).exists()
    # Rimessa nel progetto come membro: niente "Project manager" da sola.
    member.role = MEMBER
    member.save()
    assert not can_see(team.ws, video.virginia)
    from plane.atlante.models import WorkspaceLog

    assert WorkspaceLog.objects.filter(action="ruoli_tolti", project=video.project).exists()
    # Anche se una riga resta (Plane abbassa i ruoli con un aggiornamento in blocco), da ospite non conta.
    ProjectRole.objects.create(project=video.project, role="project_manager", member=video.virginia)
    ProjectMember.objects.filter(pk=member.pk).update(role=GUEST)
    assert not can_see(team.ws, video.virginia)


def _pm_of_gamma(team):
    """The member, project manager of a project of Gamma put there by an admin; and Alfa, another client."""
    gamma = Client.objects.create(workspace=team.ws, name="Gamma Palestre", code="GAM")
    alfa = Client.objects.create(workspace=team.ws, name="Alfa Biscotti", code="ALF")
    project, _ = make_project(team.ws, "GAM", [(team.membro, ADMIN), (team.admin, ADMIN)])
    ProjectClient.objects.create(project=project, client=gamma, workspace=team.ws)
    ProjectRole.objects.create(project=project, role="project_manager", member=team.membro)
    return gamma, alfa, project


def _logo(team, client):
    return logged_in(team.membro).put(
        f"{team.base}/clients/{client.id}/immagini/logo/",
        {"file": SimpleUploadedFile("logo.png", PNG, content_type="image/png")},
        format="multipart",
    )


@pytest.mark.django_db
def test_fine05_cambiare_il_cliente_non_porta_il_project_manager_su_un_altro_cliente(team):
    # Secondo revisore del giro: "Prova" collegata a Gamma, project manager da sé (permesso), poi il cliente cambia.
    gamma, alfa, _ = _pm_of_gamma(team)
    prova, _ = make_project(team.ws, "PRV", [(team.membro, ADMIN)])
    ProjectClient.objects.create(project=prova, client=gamma, workspace=team.ws)
    membro = logged_in(team.membro)
    put = membro.put(
        f"{team.base}/projects/{prova.id}/ruoli/",
        {"role": "project_manager", "member_ids": [str(team.membro.id)]},
        format="json",
    )
    assert put.status_code == 200
    cambio = membro.put(f"{team.base}/projects/{prova.id}/client/", {"client_id": str(alfa.id)}, format="json")
    assert cambio.status_code == 200
    assert not ProjectRole.objects.filter(project=prova, member=team.membro, role="project_manager").exists()
    assert _logo(team, alfa).status_code == 403


@pytest.mark.django_db
def test_fine05_duplica_progetto_per_un_altro_cliente_non_porta_il_project_manager(team):
    _, alfa, project = _pm_of_gamma(team)
    copia = logged_in(team.membro).post(
        f"{team.base}/projects/{project.id}/duplica/",
        {
            "nome": "Copia per Alfa",
            "codice": "CPAL",
            "ruoli": True,
            "cliente": str(alfa.id),
            "account": str(team.membro.id),
        },
        format="json",
    )
    assert copia.status_code == 201, copia.content
    assert not ProjectRole.objects.filter(
        project__atlante_client_link__client=alfa, member=team.membro, role="project_manager"
    ).exists()
    assert _logo(team, alfa).status_code == 403


@pytest.mark.django_db
def test_fine05_tolta_dallo_spazio_di_lavoro_e_rimessa_non_riprende_i_ruoli(team):
    _, _, project = _pm_of_gamma(team)
    assert can_see(team.ws, team.membro)
    # Plane la toglie: le righe dei progetti in blocco, poi la riga dello spazio di lavoro salvata.
    ProjectMember.objects.filter(member=team.membro).update(is_active=False)
    from plane.db.models import WorkspaceMember

    member = WorkspaceMember.objects.get(workspace=team.ws, member=team.membro)
    member.is_active = False
    member.save()
    assert not ProjectRole.objects.filter(member=team.membro).exists()
    # Rientra e viene rimessa nel progetto come semplice membro: niente Project manager da sola.
    member.is_active = True
    member.save()
    ProjectMember.objects.filter(member=team.membro, project=project).update(is_active=True, role=MEMBER)
    assert not can_see(team.ws, team.membro)


@pytest.mark.django_db
def test_fine05_un_account_spento_non_ha_piu_ruoli(team):
    _, _, _ = _pm_of_gamma(team)
    team.membro.is_active = False
    team.membro.save()
    assert not ProjectRole.objects.filter(member=team.membro).exists()
