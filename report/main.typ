#import "@preview/charged-ieee:0.1.4": ieee

// ===================================
// Thesis Title Page & Front Matter
// ===================================
#let titleDE = "Projektreport\n KI Projekt Pareto4Proc2"
#let titleEN
#let student = "Tjorven Burdorf"
#let matrnr = "22211158"
#let student2 = "Leopold Warg"
#let matrnr2 = "22211077"
#let student3 = "Philipp Hartmann"
#let matrnr3 = "22209467"
#let student4 = "Gaurvani Mangra"
#let matrnr4 = "22301618"
#let student5 = "Lorenz Burgard"
#let matrnr5 = "22309688"
#let submissiondate = "29. Juni 2026"
#let supervisor = "Robert Aufschläger"
#let secsupervisor
#let studies = "Bachelor Künstliche Intelligenz"
#let faculty = "Angewandte Informatik"

#set page("a4", numbering: "1")
#set text(font: "Libertinus Serif", lang: "de", size: 11pt)
#show heading: set block(above: 1.4em, below: 1em)

#align(center)[
  #v(3cm)
  #text(size: 20pt, weight: "bold")[#titleDE]
  
  #v(1cm)
  #text(size: 16pt)[#titleEN]
  
  #v(2.5cm)
  #text(size: 14pt)[
    Prüfungsstudienarbeit \
    
    im Studiengang #studies \
    an der Fakultät #faculty
  ]
  
  #v(2.5cm)
  #text(size: 14pt)[
    Vorgelegt von: \
    *#student* — Matrikelnummer: #matrnr \
    *#student2* — Matrikelnummer: #matrnr2 \
    *#student3* — Matrikelnummer: #matrnr3 \
    *#student4* — Matrikelnummer: #matrnr4 \
    *#student5* — Matrikelnummer: #matrnr5 \

  ]
  
  #v(1.5cm)
  #text(size: 14pt)[
    Betreuer: #supervisor \
    #if secsupervisor != none [Zweitprüfer: #secsupervisor \ ]
  ]
  
  #v(1.5cm)
  #text(size: 14pt)[
    Eingereicht am: #submissiondate
  ]
]

#pagebreak()

// ===================================
// Table of Contents
// ===================================
#outline(title: "Inhaltsverzeichnis", depth: 3, indent: auto)

#pagebreak()
#set page(numbering: "1")

// ===================================
// IEEE Paper Content
// ===================================
#show: ieee.with(
  title: titleDE,
  paper-size: "a4",
  abstract: [
    Dieser Projektreport beschreibt Konzeption, Implementierung und Evaluation eines lokal betriebenen Retrieval-Augmented-Generation-Prototyps für die Pareto Kanzlei GmbH. Das System liest interne PDF- und DOCX-Prozesshandbücher ein, zerlegt sie in durchsuchbare Textabschnitte, speichert deren Embeddings in PostgreSQL mit pgvector und beantwortet Nutzerfragen über LibreChat mit einem lokal über Ollama betriebenen Sprachmodell. Neben Systemkonzept, Deployment, Sicherheitsgrenzen und Datenschutz werden auch Evaluationsergebnisse dokumentiert. Die Auswertung zeigt, dass der Prototyp grundsätzlich funktioniert und Antworten meist am bereitgestellten Kontext bleiben. Die wichtigsten offenen Punkte liegen bei Retrieval-Qualität, Antwortzeit, inkrementeller Dokumentverarbeitung und produktionsreifen Sicherheitsmaßnahmen.
  ],
  authors: (
    (
      name: student,
      department: studies,
      organization: faculty,
      location: [Deggendorf, Germany],
    ),
    (
      name: student2,
      department: studies,
      organization: faculty,
      location: [Deggendorf, Germany]
    ),
    (
      name: student3,
      department: studies,
      organization: faculty,
      location: [Deggendorf, Germany]
    ),
    (
      name: student4,
      department: studies,
      organization: faculty,
      location: [Deggendorf, Germany]
    ),
    (
      name: student5,
      department: studies,
      organization: faculty,
      location: [Deggendorf, Germany]
    ),
  ),
  bibliography: bibliography("refs.bib", title: "Literaturverzeichnis"),
  figure-supplement: [Fig.],
)

#set heading(numbering: (..nums) => {
  let n = nums.pos()
  if n.len() == 1 {
    numbering("I.", n.at(0))
  } else if n.len() == 2 {
    numbering("1.", n.at(1))
  } else if n.len() <= 4 {
    n.slice(1).map(str).join(".")
  } else {
    none
  }
})

#show heading.where(level: 3): it => block(above: 1.2em, below: 0.6em)[
  #set text(weight: "bold", style: "normal", size: 10pt)
  #if it.numbering != none [
    #numbering(it.numbering, ..counter(heading).at(it.location()))
    #h(0.5em)
  ]
  #it.body
]

#show heading.where(level: 4): it => block(above: 1.0em, below: 0.4em)[
  #set text(weight: "bold", style: "italic", size: 10pt)
  #if it.numbering != none [
    #numbering(it.numbering, ..counter(heading).at(it.location()))
    #h(0.5em)
  ]
  #it.body
]

#show heading.where(level: 5): it => block(above: 0.8em, below: 0.4em)[
  #set text(weight: "regular", style: "italic", size: 10pt)
  #if it.numbering != none [
    #numbering(it.numbering, ..counter(heading).at(it.location()))
    #h(0.5em)
  ]
  #it.body
]

#include "kapitel1_einleitung.typ"
#import "kapitel2_methodik.typ": methodik
#methodik(student, student2, student3, student4, student5)
#include "kapitel3_sota_analyse.typ"
#include "kapitel4_funktionsweise.typ"
#include "kapitel5_implementationsdetails.typ"
#include "kapitel6_evaluation.typ"
#include "kapitel7_deployment.typ"
#include "kapitel8_security.typ"
#include "kapitel9_ausblick.typ"
