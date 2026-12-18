# CAD code generation: benchmark and RL survey

Survey begun 2026-11-07. Paper figures refer to the versions linked below.
The public Text2CAD-Bench preview includes sample prompts. The reference
STEP files require separate access. [Dataset card][text2cad-data]

## 1. Landscape

### Benchmarks (2025–2026)

| Benchmark | Task / input → output | Backend | Size | Evaluation and results |
|---|---|---|---|---|
| BenchCAD 1.0 (2605.10865) | image → code, code edit, visual/code QA | CadQuery (OCCT) | 17,900 parts, 106 industrial families, 52 anchored to 47 industry codes, and 748 edit pairs (Tables 5 and 7) | Data **CC-BY-4.0**, eval code MIT. Table 10 gives an IID-trained Qwen3-VL-2B a Vision2Code total of 0.7682 after SFT and GRPO-style training. CADEvolve v3 scores 0.6014. [Release][benchcad-release] |
| Text2CAD-Bench (2605.18430) | text → code, 4 levels | CadQuery 2.4 | 600 human-curated examples (Table 5) | Section 4.2.1 reports approximately 70–90% L3 invalidity for most models. Table 1 gives GPT-5.2 L1 IoU of 0.59 on geometric prompts and 0.62 on sequence prompts. Section 4.1.2 uses 256³ voxels and computes IoU and Chamfer only over executed samples. |
| MUSE (2605.28579v2) | text → manufacturable, assemblable B-Rep | CadQuery | 106 design instances (§4.1) | Code execution, geometric validity and design-intent alignment. With GPT-5.5 as judge, Table 9 reports final scores of 67.14% for GPT-5.5 and 53.93% for Gemini 3.1 Pro. |
| Parametric CAD Bench / cadbench.ai, v3 (2611.02659) | text + engineering drawings → native FreeCAD parametric model, agentic | FreeCAD (OCCT) | 100 tasks (§3) | Section 4 combines geometry and specification scores by harmonic mean. In the paper's September 24 snapshot (§5.1), Claude Code with Opus 5.5 has the highest overall mean reward at 61.03%. |
| CADWorld (2609.16251) | GUI computer use in FreeCAD, 11 workflow categories | FreeCAD | 200 tasks (§3) | The best tested agent reaches 17.5% task success, against the 87.0% expert reference (§4.2). |
| CADEngBench (2608.09296) | generation, functional edits, FEA, assembly | — | — | Performance is weakly aligned across engineering checks. |
| HistCAD (2602.19171) | constraint-aware history representation + editability benchmark | — | — | Metrics for whether design intent survives a parameter edit; explicit constraints matter |
| RealCADBench (2609.03773) | parametric modelling from industrial design intents | FreeCAD | — | Executability, solid IoU, surface IoU and visual-semantic identity scored separately. |
| OmniMech (2608.05539) | multimodal mechanical reconstruction, including drawings → parametric programs | — | — | Evaluated VLMs struggle with executable program synthesis. |
| CadBench (2605.10873) | render → CadQuery | CadQuery | — | Frontier models evaluated (Gemini 3.1 Pro, GPT 5.4, Opus 4.7, Kimi K2.6) |
| Also named | CADGenBench (HF), P3D-Bench, Uni-CAD, ExeCAD, CADExpert, AutoCAD bench | | | not examined |

### Models and RL work
- **CAD-Recode** (2412.14042): point cloud → CadQuery. Dataset of ~1M
  procedurally generated CadQuery programs (§3.2), released on Hugging
  Face under **CC BY-NC 4.0**. arris-gym uses the original release's
  validation split of 968 programs. [Reference replay](reports/cadrecode-validation-references.md)
- **cadrille** (2505.22914): multimodal (point cloud / image / text) →
  CadQuery. After SFT, the authors apply DPO or online Dr. CPPO to image
  inputs. The Dr. CPPO checkpoint leads the reported image and point-cloud
  comparisons across DeepCAD, Fusion360 and CC3D, with invalidity close to
  zero (Tables 2 and 3).
- **CAD-Coder** (2505.19713, NeurIPS 2025): text → CadQuery, SFT + GRPO,
  chain-of-thought, geometric reward.
- **CME-CAD** (2512.23333): multi-expert GRPO. Argues plain RL with verifiable rewards exploits paths that already pay rather than exploring.
- **ReCAD** (2512.06328): RL + VLM for parametric CAD.
- **RLCAD** (2503.18549): a CAD engine environment for learning to generate
  command sequences with revolution from B-Reps. Its project page lists
  the dataset and marks the code as forthcoming. [Project page][rlcad-project]
- **CADIR** (2608.00891): an executable IR across CAD backends for agentic
  generation and editing.
- Also seen: FEA-as-feedback agents (2605.17448), LLM4CAD-Editor
  (2606.20607), reverse parametrisation STEP → Grasshopper (2611.00777).

## 2. What the field converged on

1. BenchCAD, Text2CAD-Bench, MUSE and the CAD-Recode training corpus use
   CadQuery. Several engineering and GUI benchmarks use FreeCAD.
2. SFT followed by geometry-based RL recurs across the surveyed papers.
   CAD-Coder uses GRPO with a Chamfer reward. BenchCAD combines IoU and
   essential-operation recall in its GRPO-style training. Cadrille uses
   IoU with Dr. CPPO. The arris-gym reward combines IoU with surface,
   measures and topology terms.
3. BenchCAD's IID-trained 2B model after SFT and RL leads the evaluated
   Vision2Code models in Table 10.
4. **The field is far from saturated.** Execution failure dominates harder
   tasks (Text2CAD-Bench L3: 70–90%; sweep, loft and shell are the main
   failures). The best tested CADWorld agent completes 17.5% of tasks.
   Design-intent and engineering-validity scores vary across models.

## 3. Evaluation trade-offs

| Benchmark practice | arris-gym approach |
|---|---|
| Resolution-bound IoU from meshes (256³ in Text2CAD-Bench, 64³ in the pinned BenchCAD scorer) | B-Rep interference gives IoU where the kernel answers. A seeded estimate from mesh occupancy covers the other pairs. [Field metrics](adr/0010-the-field-metrics-agree-with-benchcads-scorer-within-a-floor-and-a-tenth.md) |
| Text2CAD-Bench averages geometry metrics over executed samples | Gym gives each program a typed status and counts failures in aggregate scores. Parametric CAD Bench and MUSE also account for failed attempts in their metrics. |
| BenchCAD verifies its parts through execution, non-degenerate volume and expert visual review. Other benchmarks also check CAD artifacts or shape validity. | The invariant checker runs on every body returned by a program |
| Execution deadlines and kernel behaviour affect repeatability | Dependency versions, typed timeouts and digests. Fidelity replay holds oracle reports fixed and matches on Linux x86-64 and AArch64. [Replay evidence](adr/0030-c2-fidelity-replays-committed-oracle-reports.md) |
| Installing a CadQuery/Open CASCADE environment adds dependencies | Gym uses the arris wheel as its geometry backend. The comparison tools keep CadQuery in a separate oracle environment. |
| HistCAD, Parametric CAD Bench and BenchCAD-Edit measure different aspects of how designs respond to edits | The planned provenance-based evaluation would check whether a tagged feature survives a parameter change. |
| Topological naming not addressed anywhere read | Provenance and roles are the kernel's contract |

## 4. What this changes in arris-gym

The project focuses on execution and verification for CAD programs.

1. **CadQuery-compatible subset over `arris.build`**. The census guides which
   forms to implement. CAD-Recode uses sketch, extrude and booleans.
   BenchCAD lists 49 CadQuery operations (§2). The subset supports the
   following work.
   - re-score existing benchmarks with checker-validated geometry and a
     reward for every result;
   - run CadQuery programs from existing models and count `unsupported_api`
     outcomes in the scores;
   - use BenchCAD and CAD-Recode data under their respective licences;
   - use the public programs as a stress corpus, with each
     agreement or disagreement with OCCT a measured fact. arris already
     has the OCCT oracle infrastructure to compare them.

   CadQuery and arris can differ in selector behavior, workplane stack
   semantics and tolerances. Fidelity compares each program against
   CadQuery on Open CASCADE and reports the disagreement class.
2. **Execution and scoring library** for external evaluations and training
   loops. The library runs programs in a sandbox and returns typed outcomes
   and deterministic rewards.
3. Proposed evaluations cover exact B-Rep reconstruction and editability
   through provenance. An edit changes a parameter, then checks whether
   tagged features survive and required dimensions hold.
4. Proposed training evaluates arris-native and CadQuery-on-arris models
   against published baselines using the same execution and scoring library.

Open questions

- Licence boundary for weights trained on CC BY-NC data.
- Whether to contact one benchmark's authors (BenchCAD: CC-BY data, MIT
  eval) about an arris backend in their harness.

## Sources
- BenchCAD — https://arxiv.org/html/2605.10865v1
- Text2CAD-Bench — https://arxiv.org/html/2605.18430v1
- MUSE — https://arxiv.org/html/2605.28579v2
- Parametric CAD Bench v3 — https://arxiv.org/html/2611.02659
- CADWorld — https://arxiv.org/html/2609.16251
- CADEngBench — https://arxiv.org/html/2608.09296v1
- HistCAD — https://arxiv.org/html/2602.19171v3
- RealCADBench — https://arxiv.org/html/2609.03773v1
- OmniMech — https://arxiv.org/abs/2608.05539
- CadBench — https://arxiv.org/html/2605.10873v1
- CAD-Recode — [paper](https://arxiv.org/pdf/2412.14042), [original dataset](https://huggingface.co/datasets/filapro/cad-recode)
- cadrille — https://arxiv.org/html/2505.22914
- CAD-Coder — https://arxiv.org/html/2505.19713v3
- CME-CAD — https://arxiv.org/html/2512.23333v1
- ReCAD — https://arxiv.org/abs/2512.06328
- RLCAD — https://arxiv.org/abs/2503.18549
- CADIR — https://arxiv.org/pdf/2608.00891
- FEA-as-feedback agents — https://arxiv.org/abs/2605.17448
- LLM4CAD-Editor — https://arxiv.org/abs/2606.20607
- Reverse parametrisation — https://arxiv.org/html/2611.00777
- Benchmarks overview (paywalled) — https://hodgesj.substack.com/p/benchmarks-for-ai-models-and-agents

[benchcad-release]: https://benchcad.com/blog/benchcad-1.html
[text2cad-data]: https://huggingface.co/datasets/AICAD/Text2CAD-Bench
[rlcad-project]: https://yinxiaolog.github.io/rlcad.github.io/
