%%
%% FILE: ismirproc.cls
%%
%% USAGE: \documentclass[<book-options>]{ismirproc}
%%
%% PURPOSE: LaTeX2e class file for the ISMIR proceedings
%%
%% Johan Pauwels (j.pauwels@qmul.ac.uk)
%%
%% \includepaper command adapted from confproc.cls
%%
%% This system is distributed in the hope that it will be useful,
%% but WITHOUT ANY WARRANTY; without even the implied warranty of
%% MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
%%


\NeedsTeXFormat{LaTeX2e}[1995/12/01]
\ProvidesClass{ismirproc}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{book}}
\ProcessOptions
\LoadClass[10pt, twoside, a4paper]{book}
\RequirePackage[T1]{fontenc}
\RequirePackage[utf8]{inputenc}
\RequirePackage{fancyhdr}
% keeps a subsection heading from being stranded at the foot of a page
\RequirePackage{needspace}
% last-resort stretch, so a stubborn line is set loose rather than
% allowed to stick out past the right margin
\setlength{\emergencystretch}{3em}
\setlength{\headheight}{22.38pt}
% headsep raised from the default 6.4mm to 10mm: the included camera-readies
% start their text ~18mm from the paper edge, so after the -7mm \includepaper
% offset they sat only 3.4mm below the header rule. 10mm restores a 7mm gap
% (5.9mm for the tightest paper) without rescaling or moving the papers.
% inner=outer: the camera-ready papers are horizontally CENTRED on the page
% (\includepaper overrides \includepdfset's 2mm binding offset), so an
% asymmetric 2.2/1.8cm text block left every paper sitting 2.5mm to the left
% of the running header on recto pages and 1.5mm to the right on verso ones.
% 1.9cm each side puts the header within 0.3mm of the paper text block on
% both sides. Trade-off: no binding gutter, which matters only in print.
\RequirePackage[inner=1.9cm,outer=1.9cm,top=2.8cm,bottom=3.0cm,headsep=10mm]{geometry}
\RequirePackage{pdfpages}
\RequirePackage{authorindex}
\RequirePackage{url}
% xurl lets long URLs break anywhere; without it the DLfM link in
% tutorials.tex ran 11.4mm past the right margin.
\RequirePackage{xurl}
\RequirePackage{multicol}
\RequirePackage{setspace}
\RequirePackage{mathptmx}  % Use times font for text and math
\RequirePackage[scaled]{helvet}
\RequirePackage{verse}
\RequirePackage{emptypage}
\RequirePackage{tabularx}
\RequirePackage{booktabs}
\RequirePackage{xcolor}
\RequirePackage{titlesec}

%% \placeholder{...} -- an editorial notice marking content that is not yet
%% the real 2026 material. Set in red so it cannot be mistaken for body text.
%% To strip every notice before publication, redefine this to swallow its
%% argument:  \renewcommand{\placeholder}[1]{}
\newcommand{\placeholder}[1]{%
  \par\medskip\noindent
  {\color{red}\itshape\small[#1]}%
  \par\medskip}
%% \arabicword{name} -- an Arabic word typeset separately by LuaLaTeX
%% (arabic/make.sh, Noto Naskh/Sans Arabic) and placed inline as a vector PDF, since
%% pdfLaTeX cannot set Arabic. Every snippet is a 12pt+5pt box at 10pt, so
%% scaling by em and lowering by its depth keeps it on the text baseline at
%% any size (body text, headings, table of contents). \smash keeps the
%% box (taller than the visible glyphs) from loosening the line spacing.
\DeclareRobustCommand{\arabicword}[1]{%
  \smash{\raisebox{-0.5em}{\includegraphics[height=1.7em]{arabic/#1}}}}
\RequirePackage{hyperref}


\graphicspath{ {./logos/} }
% Custom environment to auto-indent long reviewers when split over two lines
\newenvironment{reviewers}
 {\setlength{\leftmargini}{0em}%
  \setlength{\vindent}{1em}%
  \begin{verse}}
 {\end{verse}}
% Custom colours for sponsor section
\definecolor{platinum}{gray}{0.82}
\definecolor{gold}{RGB}{191, 144, 0}
\definecolor{silver}{RGB}{183, 183, 183}
% Vertical centering of logos
\renewcommand\tabularxcolumn[1]{m{#1}}
% Use space between paragraphs instead of indentation
\setlength{\parskip}{\medskipamount}
\setlength{\parindent}{0pt}
% Colour links
\hypersetup{colorlinks=true, urlcolor=Blue, linkcolor=black}

\newcommand*{\speaker}[1]{\textsf{\Large #1}}

% Include fonts from embedded pdfs even if they already exist
% http://tex.stackexchange.com/q/162711/97428
\pdfinclusioncopyfonts 1
\pdfminorversion=7

%
% Header/footer layout
%
\pagestyle{fancy}
\setlength{\footskip}{50pt}
\lhead[\@ifundefined{procshort}{\proctitle}{\procshort}]{}
\rhead[]{\@ifundefined{procshort}{\proctitle}{\procshort}}
\lfoot{}
\cfoot{\thepage}

%
% Included article layout (twoside offset)
%
\includepdfset{offset=2mm 0}

\makeatletter
\def\addtoauthorindex#1{%
  \@for\@myauth:=#1\do{\aimention{\@myauth}}}
\makeatother
% New command to add pdf articles run like following:
% \includepaper[offset]{title}{comma_separated_authors}{pdffile}
\newsavebox\mybox
\newcommand{\includepaper}[4][0 -7mm]{%
  \refstepcounter{subsection}
  \phantomsection
  \addcontentsline{toc}{section}{#2\texorpdfstring{\\\textit{#3}}{}}%
  \addtoauthorindex{#3}
  % this is to get the number of pages in the pdf
  \savebox\mybox{\includegraphics{#4}}
  \ifthenelse{\pdflastximagepages>1}{% pdftex
    % first page carries the paper's own copyright block, so no header there
    \includepdf[scale=1.0,offset=#1, pages=1,pagecommand=\thispagestyle{plain}]{#4}%
    % 2026 camera-readies have no running header of their own, so add the
    % proceedings one on the remaining pages (as in 202x/2023)
    \includepdf[scale=1.0,offset=#1, pages=2-,pagecommand=\thispagestyle{fancy}]{#4}%
  }{%
    \includepdf[scale=1/0,offset=#1, pages=1,pagecommand=\thispagestyle{plain}]{#4}%
  }
}

\endinput
