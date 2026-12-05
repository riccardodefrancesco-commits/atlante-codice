/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssue, TIssuePriorities } from "@plane/types";

export type TAtlanteClient = {
  id: string;
  name: string;
  code: string;
  color: string;
  internal_contact: string | null;
  email: string;
  website: string;
  internal_notes: string;
  /** Revision rounds included in the contract: the others are paid. */
  included_revisions: number;
  /** The versions of the logo and of the symbol (pezzo 6), only the ones there: they go in the address. */
  images?: { logo?: string; simbolo?: string };
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  project_count?: number;
  open_issues?: number;
  overdue_issues?: number;
};

/** What the client window sends: the fields a person can change. */
export type TAtlanteClientFormData = Pick<
  TAtlanteClient,
  "name" | "code" | "color" | "internal_contact" | "email" | "website" | "internal_notes" | "included_revisions"
>;

export type TAtlanteProjectClient = {
  project_id: string;
  client_id: string;
};

/** A project of a client, with its progress. */
export type TAtlanteClientProject = {
  id: string;
  name: string;
  identifier: string;
  archived_at: string | null;
  /** A guest who sees only their own tasks: no numbers of the others, null and not zero (riprova del pezzo 6). */
  limited?: boolean;
  total_issues: number | null;
  completed_issues: number | null;
  open_issues: number | null;
  overdue_issues: number | null;
  /** The progress of the list of projects (pezzo 6): the month for the continuous projects, the whole project for
   * the ones with an end. */
  done: number | null;
  total: number | null;
  progress_text: string;
};

export type TAtlanteStateGroup = "backlog" | "unstarted" | "started" | "completed" | "cancelled";

/** A work item of a client, as the client card shows it. */
export type TAtlanteClientIssue = {
  id: string;
  name: string;
  sequence_id: number;
  project_id: string;
  project_identifier: string;
  project_name: string;
  state_name: string | null;
  state_group: TAtlanteStateGroup | null;
  state_color: string | null;
  priority: string;
  target_date: string | null;
  overdue: boolean;
  assignee_ids: string[];
};

export type TAtlanteClientIssues = {
  total: number;
  overdue: number;
  truncated: boolean;
  counts: Record<TAtlanteStateGroup, number>;
  results: TAtlanteClientIssue[];
};

/** The client of a work item: its own, or its project's ("project"); editable only in projects without a client. */
export type TAtlanteIssueClient = {
  issue_id: string;
  client_id: string | null;
  source: "issue" | "project" | null;
  editable: boolean;
};

/** A phase of the project's template, linked to one of its states (assaggio B). */
export type TAtlantePhaseRule = {
  state_id: string;
  phase: string;
  phase_name: string;
  executor: string | null;
  executor_name: string;
  deadline: string;
};

/** Template, roles and phase rules of a project. */
export type TAtlanteProjectTemplate = {
  project_id: string;
  template: string | null;
  templates: { key: string; name: string }[];
  /** Phases added to the template after it was applied: applying it again adds them. */
  missing_phases: string[];
  roles: { key: string; name: string; member_ids: string[] }[];
  phases: TAtlantePhaseRule[];
};

/** The choices made on one task: responsible person, roles, dates, and its current phase. */
export type TAtlanteTaskChoices = {
  issue_id: string;
  template: string | null;
  responsabile: { member_id: string | null; source: "task" | "project" | null };
  roles: {
    key: string;
    name: string;
    member_ids: string[];
    project_member_ids: string[];
    /** Chosen in a phase by who has it (the editor in Girato): empty until chosen (Rick, 16 November). */
    chosen_in_phase?: boolean;
  }[];
  dates: { key: string; name: string; day: string | null }[];
  /** In a phase that gives the work, without executor (design system, table 14). */
  to_assign: boolean;
  /** The kind of work (video, copertina, post...), and the ones to choose from. */
  work_type: string | null;
  work_types: { key: string; name: string }[];
  phase: {
    key: string;
    name: string;
    executor_name: string;
    deadline: string;
    entered_at: string | null;
    rule: string;
  } | null;
};

/** null goes back to the project's choice, or removes the date. */
export type TAtlanteTaskChoicesUpdate = Record<string, string | string[] | null>;

/** A task in the Home lists "Da assegnare" and "Senza responsabile". */
export type TAtlanteHomeTask = {
  id: string;
  name: string;
  sequence_id: number;
  project_id: string;
  project_identifier: string;
  state_name: string | null;
  state_color: string | null;
  target_date: string | null;
};

export type TAtlanteHomeTasks = {
  to_assign: TAtlanteHomeTask[];
  approvals: TAtlanteHomeApproval[];
  /** Only for workspace admins, otherwise null. */
  without_responsible: TAtlanteHomeTask[] | null;
};

/** The client's approval of a task (assaggio F; design system, table 15). */
export type TAtlanteApproval = {
  /** Until the portal: "da_inviare" until the team presses "Inviato al cliente". */
  status: "da_inviare" | "attesa" | "approvata" | "approvata_auto" | "modifiche";
  consent: boolean;
  phase_name: string;
  sent_on: string | null;
  sent_by: string | null;
  reminder_on: string | null;
  /** The client's last day, included (the day of sending does not count). */
  due_on: string | null;
  days_left: number | null;
  reminder_day: boolean;
  /** From the sixteenth day: the silent consent, to be confirmed by a person. */
  to_confirm: boolean;
  late: boolean;
  approved_from: string | null;
  approve_to: string | null;
  /** The file sent to the client (_1 the first version); the rounds of the contract; the rounds the client asked
   * so far: with 2 included the third request is the first paid (Rick, 10 November). */
  round: number;
  included: number;
  used: number;
  counts_round: boolean;
  note: string;
  decided_at: string | null;
  decided_by: string | null;
  next_state_name: string | null;
  client_name: string | null;
  visible: boolean;
  /** The reference of a correction for the kind of work of the task (Revisioni section). */
  reference: TAtlanteReference;
};

/** A client's approval waiting, in the Home of the responsible person. */
export type TAtlanteHomeApproval = TAtlanteHomeTask & {
  ready: boolean;
  days_left: number | null;
  reminder_day: boolean;
  to_confirm: boolean;
  consent: boolean;
  client_code: string | null;
  client_color: string | null;
};

/** What the client still has to send for a task (article 5.4): while it is missing the delivery days wait. */
export type TAtlanteMaterials = {
  missing: string;
  requested_on: string;
  requested_by: string | null;
  /** The phase counts from the assignment, so its delivery date waits; a date of the task does not. */
  stops_deadline: boolean;
};

/** A person in the Revisioni section: who wrote, who did, who corrects. */
export type TAtlantePerson = { id: string; name: string };

/** A row with a tick: what to correct, with its optional reference (minute, slide, page, element) or image. */
export type TAtlanteCorrection = {
  id: string;
  text: string;
  reference: string;
  attachment: { id: string; name: string; url: string } | null;
  author: TAtlantePerson | null;
  created_at: string;
  done_at: string | null;
  done_by: TAtlantePerson | null;
};

/** A pass of the internal review, with the "Visto" of each reviewer. */
export type TAtlanteInternalBlock = {
  kind: "interna";
  id: string;
  /** The revision round in progress when the review opened: 0 is the first version. */
  round: number;
  /** That round is past the ones of the contract: "giro extra 1", "giro extra 2". */
  extra: boolean;
  /** Which paid round it is, 0 while the rounds of the contract last (Rick, 11 November). */
  extra_number: number;
  date: string;
  moment: string;
  open: boolean;
  current: boolean;
  reviewers: { id: string; name: string; seen_at: string | null; corrections: number }[];
  seen: number;
  all_seen_at: string | null;
  /** Who corrects, while the review is open: the people of the phase the work came from. */
  fixers: TAtlantePerson[];
  corrections: TAtlanteCorrection[];
};

/** The changes the client asked, recorded by the team until the portal. */
export type TAtlanteClientBlock = {
  kind: "cliente";
  id: string;
  /** The file the client looked at: _1 the first version. A request that counts starts the round with this number. */
  round: number;
  date: string | null;
  moment: string;
  recorded_by: string | null;
  note: string;
  /** A full revision round (file _2), or a micro fix that does not count. */
  counts: boolean;
  change: string;
  new_round: number;
  extra: boolean;
  extra_number: number;
  current: boolean;
  latest: boolean;
  corrections: TAtlanteCorrection[];
};

export type TAtlanteReviewBlock = TAtlanteInternalBlock | TAtlanteClientBlock;

/** Kind of reference of a correction, from the kind of work of the task; "immagine": an attached image. */
export type TAtlanteReference = "minuto" | "slide" | "pagina" | "elemento" | "immagine" | null;

/** The Revisioni section of a task (screen 10): every round, newest first. */
export type TAtlanteReviews = {
  work_type: string | null;
  reference: TAtlanteReference;
  /** The revision rounds the client asked so far (0: still the first version), and the ones of the contract. */
  round: number;
  included: number;
  extra: boolean;
  extra_number: number;
  blocks: TAtlanteReviewBlock[];
  me: { id: string; can_mark_seen: boolean; can_change_type: boolean };
  changes_fixers: TAtlantePerson[];
};

/** A correction written in the section or with the client's changes. */
export type TAtlanteNewCorrection = { testo: string; riferimento?: string; allegato?: string };

export type TAtlanteReviewAction =
  | { azione: "visto" }
  | ({ azione: "correzione" } & TAtlanteNewCorrection)
  | { azione: "fatta"; correzione: string; fatta: boolean }
  | { azione: "cambia"; conta: boolean };

/** The sheet of a task (screen 9, release 0.5): the button "Passa a <fase dopo>" for this person, the
 * sections as they left them, the @ mention not read yet, and when the round in progress started. */
export type TAtlanteSheetSectionKey =
  | "descrizione"
  | "revisioni"
  | "commenti"
  | "file"
  | "sotto_task"
  | "dettagli"
  | "storico";

/** Closing a task in Fatto (compito 03, pezzo 7): what the notice says, asked just before the task moves. */
export type TAtlanteClosing = {
  code: string;
  name: string;
  from: string | null;
  skipped: string[];
  /** "Ha saltato Approvazione cliente e Schedulato o pubblicato." */
  skipped_text: string;
  corrections: number;
  subtasks: number;
  /** The channels arrive with the 0.6 (docs/proposta-canali.md): until then null. */
  channels: number | null;
  /** "Restano 2 correzioni senza spunta e 1 sotto-task da fare." */
  open_text: string;
  in_order: boolean;
  /** Faust celebrates: everything in order and "Festeggia con Faust" says so. */
  faust: boolean;
};

export type TAtlanteFaustChoice = "sempre" | "speciali" | "mai";

export type TAtlanteSheet = {
  issue_id: string;
  state_name: string | null;
  pass: { state_id: string; name: string; enabled: boolean; reason: string | null; closes?: boolean } | null;
  /** Only in the answer of a "passa" that closed the task. */
  closing?: TAtlanteClosing;
  sections: Partial<Record<TAtlanteSheetSectionKey, { mode: "chiusa" | "aperta"; at: string }>>;
  mention: { comment_id: string; at: string } | null;
  round_since: string | null;
};

export type TAtlanteSheetAction =
  | { azione: "passa" }
  | { azione: "sezione"; sezione: TAtlanteSheetSectionKey; modo: "chiusa" | "aperta" }
  | { azione: "letto" };

/** The Home by role and Il tuo lavoro (compito 03, pezzo 2): the rows of the tasks where a person has a part. */
export type TAtlanteWorkPart = "adesso" | "guardare" | "arrivo" | "fatta" | "team" | "assegnare";
export type TAtlanteHomeBucket = "ritardo" | "oggi" | "domani" | "settimana";
/** A piece of a sentence: bold, late in red, or plain. */
export type TAtlanteSentencePiece = [string, "b" | "r" | null];

export type TAtlanteWorkRow = {
  id: string;
  project_id: string;
  code: string;
  title: string;
  project_name: string;
  /** The whole name of the project, also when the row already says the client. */
  project_full_name?: string;
  client: { id?: string; code: string; name?: string; color: string } | null;
  phase: { state_id: string; name: string; color: string; group: string; key: string | null; client_phase: boolean };
  due: string | null;
  late: boolean;
  published: string | null;
  priority: TIssuePriorities;
  urgency: string;
  work_type: string | null;
  work_type_name: string;
  executor_ids: string[];
  labels: { name: string; color: string }[];
  part: TAtlanteWorkPart;
  note: string;
  template: string | null;
  pass?: { state_id: string; name: string; enabled: boolean; reason: string | null; closes?: boolean } | null;
  bucket?: TAtlanteHomeBucket;
  group?: string;
  done_at?: string;
  /** Done: who moved the task on, when it was not the person ("passata da Davide a"). */
  done_by?: string | null;
  urgency_label?: string;
  missing?: string;
};

export type TAtlanteWeekTask = { id: string; project_id: string; title: string; color: string | null; late: boolean };
export type TAtlanteWeekCell = {
  date: string;
  short: string;
  number: number;
  today: boolean;
  past: boolean;
  holiday: boolean;
  tasks?: TAtlanteWeekTask[];
  deliveries?: number;
  releases?: number;
  late?: number;
};

export type TAtlanteHomeAsk = {
  id: string;
  kind: "tocca" | "correzioni" | "menzione";
  text: TAtlanteSentencePiece[];
  issue_id: string | null;
  project_id: string | null;
  actor: { id: string; name: string; avatar_url: string | null } | null;
  client_actor: boolean;
  when: string;
  client: { code: string; color: string } | null;
};

export type TAtlanteFreeBox = {
  date: string;
  count: number;
  full: boolean;
  shooting: string | null;
  holiday: boolean;
  tasks: { id: string; project_id: string; title: string; code: string }[];
};

export type TAtlanteHomePanel =
  | "ti_chiedono"
  | "tuoi_progetti"
  | "da_assegnare"
  | "approvazioni"
  | "stato_progetti"
  | "chi_libero";

export type TAtlanteHome = {
  today: string;
  date_text: string;
  name: string;
  kind: "esegue" | "segue" | "coordina";
  panels: TAtlanteHomePanel[];
  buckets: Record<TAtlanteHomeBucket | "fatte", string>;
  sentence: TAtlanteSentencePiece[];
  week: {
    days: TAtlanteWeekCell[];
    next: { deliveries: number; days_text?: string; releases?: number };
  };
  mine: TAtlanteWorkRow[];
  mine_counts: Partial<Record<TAtlanteHomeBucket, number>>;
  team: TAtlanteWorkRow[];
  team_counts: Partial<Record<TAtlanteHomeBucket, number>>;
  done_today: TAtlanteWorkRow[];
  /** `since`: "ieri", or the name of the working day before when it is not yesterday ("venerdì", #102). */
  ti_chiedono: { count: number; rows: TAtlanteHomeAsk[]; since: string } | null;
  tuoi_progetti:
    | {
        project_id: string;
        name: string;
        /** The real name, when two projects of the client would read the same. */
        full_name?: string | null;
        client: TAtlanteWorkRow["client"];
        count: number;
      }[]
    | null;
  da_assegnare: TAtlanteWorkRow[] | null;
  /** The projects without an Account that have open tasks nobody follows, for who coordinates: the most tasks first. */
  progetti_senza_account?: {
    count: number;
    rows: { project_id: string; name: string; client: { code: string; color: string } | null; tasks: number }[];
  } | null;
  approvazioni:
    | {
        id: string;
        project_id: string;
        title: string;
        client: { code: string; color: string } | null;
        status: string;
        tone: "warning" | null;
      }[]
    | null;
  stato_progetti:
    | {
        project_id: string;
        name: string;
        client: { code: string; color: string } | null;
        open: number;
        late: number;
        done: number;
        total: number;
      }[]
    | null;
  chi_libero: {
    days: TAtlanteWeekCell[];
    people: {
      id: string;
      name: string;
      avatar_url: string | null;
      work: string;
      week: number;
      boxes: TAtlanteFreeBox[];
    }[];
  } | null;
};

export type TAtlanteAssignPerson = {
  id: string;
  name: string;
  avatar_url: string | null;
  total: number;
  detail: string;
  full: boolean;
};

export type TAtlanteAssignMenu = {
  issue_id: string;
  title: string;
  due_text: string;
  work: string;
  candidates: TAtlanteAssignPerson[];
  everybody: TAtlanteAssignPerson[];
};

export type TAtlanteYourWork = {
  today: string;
  person_id: string;
  groups: { key: string; label: string }[];
  rows: TAtlanteWorkRow[];
  done: { label: string; count: number; previous_label: string; previous_count: number; rows: TAtlanteWorkRow[] };
};

/** The calendars (compito 03, pezzo 3): a task on the day the person looks at. */
export type TAtlanteCalendarState = "rit" | "" | "arrivo" | "fatta";
export type TAtlanteCalendarEntry = TAtlanteWorkRow & {
  day: string;
  state: TAtlanteCalendarState;
  done_on?: string;
  /** On the way: who works on it before the person (the box that opens passing over it). */
  before?: { after: string; people: string[]; phase: string; late: string; dates: string; cover_of: string };
};
export type TAtlanteCalendar = {
  today: string;
  which: "consegna" | "pubblicazione";
  editable?: boolean;
  entries: TAtlanteCalendarEntry[];
};

/** The Sfera di cristallo and the Board of Il tuo lavoro (compito 03, pezzo 4): the tasks as Plane's lists give
 * them, with their moment (the column). */
export type TAtlanteMoment =
  | "da_iniziare"
  | "in_lavorazione"
  | "revisione_interna"
  | "dal_cliente"
  | "da_pubblicare"
  | "fatto";
export type TAtlanteBoardIssue = TIssue & {
  atlante_moment: TAtlanteMoment;
  /** The column of the task in the Board by phase (pezzo 9): the phase of its template, or "stato:<nome>" for a
   * phase the admins made by hand in its project. */
  atlante_phase?: string | null;
  /** Il tuo lavoro: it is the person's turn, it is on its way to them, or they finished their part. */
  atlante_part?: "adesso" | "arrivo" | "fatta";
  atlante_done_on?: string | null;
  /** Done: who moved the task on, when it was not the person ("Chiusa da Davide"). */
  atlante_done_by?: string | null;
};
/** A column of the Board by phase: a real phase, with the name, the group and the color of its template. */
export type TAtlantePhaseColumn = { key: string; name: string; group: string; color: string };
/** For each project, the state of every phase: where a card left on a column goes, where a new task is born. */
export type TAtlantePhaseStates = Record<string, Record<string, string>>;
export type TAtlanteSfera = {
  today: string;
  admin: boolean;
  followed_project_ids: string[];
  issues: TAtlanteBoardIssue[];
  /** The path of each kind of work: the columns of the Board by phase (pezzo 9). */
  phases?: Record<string, TAtlantePhaseColumn[]>;
  phase_states?: TAtlantePhaseStates;
};
/** What a saved view of the Sfera remembers (compito 03, pezzo 9; apps/api/plane/atlante/sfera_views.py). */
export type TAtlanteSferaViewSettings = {
  layout: "bacheca" | "elenco" | "calendario" | "tabella";
  columns: "momenti" | "fasi";
  rows: "cliente" | "persona" | "tipo" | "progetto" | "nessuna";
  groups: "cliente" | "persona" | "tipo" | "progetto" | "momento";
  executor: string | null;
  clients: string[];
  workType: string | null;
  delivery: "tutte" | "ritardo" | "oggi" | "settimana" | "prossima";
  onlyFollowed: boolean | null;
  closedPhases: string[];
};
export type TAtlanteSferaViewAccess = "io" | "sfera";
export type TAtlanteSferaView = {
  id: string;
  name: string;
  access: TAtlanteSferaViewAccess;
  owner_id: string;
  mine: boolean;
  can_edit: boolean;
  settings: TAtlanteSferaViewSettings;
  /** Plane's "Filtri" of the view, as its lists send them. */
  filters: Record<string, unknown>;
};
export type TAtlanteSferaProjects = { project_ids: string[]; phase_states: TAtlantePhaseStates };
export type TAtlanteYourWorkBoard = { today: string; issues: TAtlanteBoardIssue[] };
