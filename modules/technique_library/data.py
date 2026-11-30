"""Scientific content for the CELLNEXUS Technique Library.

All content is general, textbook-level cell-biology knowledge summarised
for the library. No references or citations are invented here.
"""

from __future__ import annotations

CATEGORIES = [
    "Microscopy",
    "Live-cell & Culture",
    "Separation & Sorting",
    "Molecular & Genomic",
]

TECHNIQUES = [
    {
        "id": "light-phase-contrast",
        "name": "Light and Phase-Contrast Microscopy",
        "category": "Microscopy",
        "principle": (
            "Brightfield light microscopy forms an image from light transmitted "
            "through a specimen, with contrast arising from absorption and "
            "scattering. Phase-contrast microscopy converts small differences in "
            "the refractive index and thickness of transparent specimens into "
            "visible differences in brightness. Unstained living cells, which "
            "absorb little light, therefore become visible without dyes that "
            "might perturb them."
        ),
        "mechanism": (
            "A condenser focuses light on the specimen and an objective lens "
            "magnifies the transmitted light. In phase contrast, an annular "
            "diaphragm and a phase plate in the objective shift the phase of "
            "the background light relative to light scattered by the specimen, "
            "so phase differences interfere constructively or destructively at "
            "the image plane. The result is a high-contrast image of otherwise "
            "nearly transparent cells."
        ),
        "workflow": [
            "Prepare the specimen on a clean slide or in a culture dish, keeping living cells in suitable medium and temperature.",
            "Select an appropriate objective and, for phase contrast, match the condenser annulus to the objective phase ring.",
            "Adjust illumination, focus and condenser alignment (Kohler illumination where available).",
            "Acquire images at a consistent magnification and exposure, including a scale reference where possible.",
            "Record the microscope settings, objective, and any calibration so the observation is reproducible.",
        ],
        "information": (
            "Cell morphology, size, shape, confluence, motility, division, "
            "and the general organisation of tissues and cultures. Phase "
            "contrast is especially useful for observing living, unstained cells "
            "over time, but it does not by itself identify specific molecules."
        ),
        "applications": [
            "Routine inspection of cell cultures for confluence, morphology and contamination.",
            "Observation of cell division, migration and cell-cell interactions in living cells.",
            "Counting cells and assessing viability in combination with suitable stains.",
            "Teaching and screening before more specialised imaging is applied.",
        ],
        "advantages": [
            "Simple, fast, inexpensive and widely available.",
            "Can image living, unstained cells without phototoxic dyes.",
            "Suitable for routine culture checks and time-lapse observation.",
            "Minimal sample preparation compared with electron microscopy.",
        ],
        "limitations": [
            "Resolution is limited by diffraction to roughly 200 nm for visible light.",
            "Brightfield gives poor contrast for transparent, unstained specimens.",
            "Phase contrast can produce halo artefacts around dense structures.",
            "It provides little molecular specificity without additional labelling.",
        ],
        "computational_opportunities": [
            "Automated cell counting, confluence estimation and morphology measurement from images.",
            "Contrast enhancement, background correction and denoising of phase-contrast images.",
            "Segmentation and tracking of cells in time-lapse sequences.",
            "Batch processing and reproducible measurement tables in the Image Lab.",
        ],
        "cellnexus_module": "Image Lab",
    },
    {
        "id": "fluorescence-confocal",
        "name": "Fluorescence and Confocal Microscopy",
        "category": "Microscopy",
        "principle": (
            "Fluorescence microscopy uses fluorophores that absorb light at one "
            "wavelength and emit it at a longer wavelength, so labelled "
            "structures appear bright against a dark background. Confocal "
            "microscopy adds a pinhole that rejects out-of-focus light, "
            "allowing thin optical sections to be collected. Stacking those "
            "sections reconstructs three-dimensional structure."
        ),
        "mechanism": (
            "Excitation light, selected by filters or lasers, excites a "
            "fluorophore, which returns to its ground state by emitting "
            "fluorescence. Dichroic mirrors and emission filters separate the "
            "weaker emitted light from the excitation light. In a confocal "
            "microscope a laser scans the specimen point by point and a pinhole "
            "in front of the detector admits light mainly from the focal plane."
        ),
        "workflow": [
            "Label the target of interest with a fluorophore, for example by immunofluorescence, a fluorescent protein, or a specific dye.",
            "Fix or prepare live specimens as appropriate and mount them to minimise background fluorescence.",
            "Choose excitation and emission settings that match each fluorophore and minimise spectral overlap.",
            "Acquire single images or z-stacks, controlling laser power and exposure to limit photobleaching.",
            "Check single-stain controls and record acquisition settings for every channel.",
        ],
        "information": (
            "The location and relative abundance of labelled proteins, "
            "organelles, nucleic acids and other structures, their "
            "co-localisation, and their three-dimensional distribution within "
            "cells and tissues. With live-cell probes it can also report "
            "dynamic processes such as calcium signalling."
        ),
        "applications": [
            "Localising proteins and organelles within cells and tissues.",
            "Assessing co-localisation of two or more labelled targets.",
            "Three-dimensional reconstruction of cells and tissue structures from z-stacks.",
            "Live-cell imaging of fluorescently tagged proteins and reporters.",
        ],
        "advantages": [
            "High molecular specificity through selective labelling.",
            "Multiple targets can be imaged in parallel in different colour channels.",
            "Confocal imaging gives optical sectioning and improved contrast in thick specimens.",
            "Compatible with quantitative intensity measurements when acquisition is controlled.",
        ],
        "limitations": [
            "Fluorophores photobleach and excitation light can damage living cells.",
            "Spectral overlap between channels can cause bleed-through.",
            "Antibody or dye specificity must be validated; labelling can alter the target.",
            "Resolution remains diffraction-limited unless super-resolution methods are used.",
        ],
        "computational_opportunities": [
            "Multi-channel segmentation, intensity quantification and co-localisation analysis.",
            "Deconvolution, background subtraction and z-stack reconstruction.",
            "Automated counting of labelled structures and measurement of their size and shape.",
            "Standardised, reproducible intensity measurements in the Image Lab.",
        ],
        "cellnexus_module": "Image Lab",
    },
    {
        "id": "electron-microscopy",
        "name": "Electron Microscopy (TEM and SEM)",
        "category": "Microscopy",
        "principle": (
            "Electron microscopy uses a beam of electrons, whose wavelength is "
            "far shorter than that of visible light, to achieve much higher "
            "resolution than light microscopy. Transmission electron microscopy "
            "(TEM) passes electrons through a very thin specimen to reveal "
            "internal ultrastructure. Scanning electron microscopy (SEM) scans "
            "a focused beam over a specimen surface and detects emitted "
            "electrons to reveal surface topography."
        ),
        "mechanism": (
            "An electron gun produces a beam that is focused by electromagnetic "
            "lenses in a vacuum column. In TEM, electrons transmitted through "
            "the specimen form an image on a detector, with contrast from "
            "electron scattering and heavy-metal stains. In SEM, the beam "
            "raster-scans the surface and secondary or backscattered electrons "
            "are collected to build an image point by point."
        ),
        "workflow": [
            "Fix the specimen to preserve ultrastructure, typically with aldehydes and, for TEM, post-fixation with osmium tetroxide.",
            "Dehydrate the specimen and, for TEM, embed it in resin and cut ultrathin sections; for SEM, dry and coat it with a conductive layer.",
            "Mount the specimen in the microscope vacuum chamber and select accelerating voltage and magnification.",
            "Acquire images systematically, recording magnification, voltage and scale.",
            "Interpret images with knowledge of preparation artefacts and validate findings with complementary methods.",
        ],
        "information": (
            "Ultrastructural detail at nanometre scale: membranes, organelles, "
            "cytoskeletal elements, vesicles, viruses and cell-surface "
            "features. TEM emphasises internal structure, while SEM emphasises "
            "surface morphology and three-dimensional appearance."
        ),
        "applications": [
            "Visualising organelle ultrastructure, membranes and cytoskeleton.",
            "Characterising viruses, nanoparticles and cell-surface features.",
            "Studying tissue ultrastructure in pathology and materials biology.",
            "Validating structures first observed by light microscopy at higher resolution.",
        ],
        "advantages": [
            "Resolution far beyond light microscopy, down to the nanometre scale.",
            "Reveals ultrastructural detail invisible to light microscopy.",
            "SEM provides detailed surface and three-dimensional information.",
            "Well suited to structural validation of cells and tissues.",
        ],
        "limitations": [
            "Specimens must be fixed, dehydrated and viewed in vacuum, so living cells cannot be imaged.",
            "Sample preparation is lengthy and can introduce artefacts.",
            "Equipment and maintenance are expensive and require specialist training.",
            "Images are typically grayscale and the field of view is small at high magnification.",
        ],
        "computational_opportunities": [
            "Automated measurement of organelle size, shape and density from electron micrographs.",
            "Image enhancement, denoising and contrast adjustment of high-resolution micrographs.",
            "Segmentation and counting of vesicles, particles and other ultrastructural features.",
            "Quantitative morphometry and reproducible measurement export in the Image Lab.",
        ],
        "cellnexus_module": "Image Lab",
    },
    {
        "id": "live-cell-imaging",
        "name": "Live-Cell Imaging",
        "category": "Live-cell & Culture",
        "principle": (
            "Live-cell imaging observes cells while they remain alive and "
            "functioning, rather than at a single fixed time point. It relies "
            "on maintaining physiological temperature, pH, humidity and gas "
            "composition on the microscope stage, and on gentle illumination "
            "and labelling. Repeated imaging over minutes to days reveals "
            "dynamics that a fixed snapshot cannot."
        ),
        "mechanism": (
            "Cells are held in an environmental chamber on the microscope and "
            "imaged at intervals with brightfield, phase-contrast, fluorescence "
            "or other contrast methods. Fluorescent reporters, dyes or "
            "genetically encoded tags report the location or activity of "
            "molecules of interest. Time-lapse acquisition produces a sequence "
            "that can be played back and analysed frame by frame."
        ),
        "workflow": [
            "Culture cells in an imaging-compatible dish or chamber and label them only as much as the experiment requires.",
            "Set up the environmental chamber for temperature, CO2 and humidity, and allow it to stabilise.",
            "Choose imaging settings that balance signal against phototoxicity and photobleaching.",
            "Acquire a time-lapse series with consistent intervals, focus and exposure.",
            "Analyse the series for movement, division, intensity changes and other dynamics, and record all acquisition parameters.",
        ],
        "information": (
            "Dynamic cellular behaviour: migration, division, growth, "
            "organelle movement, protein relocalisation, signalling dynamics "
            "and responses to treatments over time. It links molecular events "
            "to their timing in individual living cells."
        ),
        "applications": [
            "Tracking cell migration, division and differentiation over time.",
            "Monitoring responses to drugs, stimuli or genetic perturbations.",
            "Studying organelle dynamics and protein trafficking in living cells.",
            "Observing cell-cell interactions and collective behaviour.",
        ],
        "advantages": [
            "Reveals temporal dynamics invisible in fixed samples.",
            "Each cell can serve as its own control over time.",
            "Can be combined with fluorescent reporters for molecular readouts.",
            "Reduces the need to infer dynamics from many separate fixed time points.",
        ],
        "limitations": [
            "Prolonged illumination can cause phototoxicity and photobleaching.",
            "Maintaining physiological conditions on the microscope is demanding.",
            "Fluorescent labels may perturb the process being studied.",
            "Large time-lapse datasets require substantial storage and analysis.",
        ],
        "computational_opportunities": [
            "Automated cell tracking, lineage tracing and motility analysis.",
            "Time-series analysis of intensity, area and shape changes.",
            "Drift correction, focus stabilisation and batch processing of time-lapse data.",
            "Fitting growth and dynamic models to measured time series in the Mathematical Lab.",
        ],
        "cellnexus_module": "Image Lab",
    },
    {
        "id": "cell-culture-organoid",
        "name": "Cell Culture and Organoid Technology",
        "category": "Live-cell & Culture",
        "principle": (
            "Cell culture maintains cells outside the body in a controlled "
            "environment of medium, growth factors, temperature and gases, "
            "allowing their behaviour to be studied and manipulated. Organoids "
            "extend this idea: stem or progenitor cells self-organise in a "
            "three-dimensional matrix into miniature structures that reproduce "
            "some features of the tissue of origin, including multiple cell "
            "types and spatial organisation."
        ),
        "mechanism": (
            "Cells are grown in medium that supplies nutrients, salts, growth "
            "factors and, where needed, serum or defined supplements. Adherent "
            "cells attach to a treated surface, while suspension cells grow "
            "free in medium. For organoids, cells are embedded in an "
            "extracellular-matrix-like gel and given signals that guide "
            "self-organisation into tissue-like structures."
        ),
        "workflow": [
            "Obtain cells from a tissue, a cell line or a stem-cell source and confirm their identity and mycoplasma status.",
            "Seed cells at a defined density in suitable medium and culture conditions.",
            "Maintain cultures by feeding, passaging and monitoring morphology, confluence and contamination.",
            "For organoids, embed cells in matrix, apply differentiation factors, and allow structures to develop over days to weeks.",
            "Characterise the cultures by imaging, marker staining or molecular assays, and record passage number and conditions.",
        ],
        "information": (
            "Cell growth, survival, morphology, differentiation and response "
            "to treatments under controlled conditions. Organoids additionally "
            "provide information about tissue-like organisation, cell-type "
            "diversity and self-organisation that two-dimensional cultures "
            "cannot reproduce."
        ),
        "applications": [
            "Studying cell growth, differentiation and signalling in a controlled system.",
            "Disease modelling using patient-derived cells and organoids.",
            "Drug screening and toxicity testing before animal or clinical studies.",
            "Producing cells and tissue-like structures for research and regenerative medicine.",
        ],
        "advantages": [
            "A controlled, manipulable system for testing hypotheses.",
            "Organoids capture more tissue-like complexity than monolayer culture.",
            "Patient-derived models can reflect individual disease biology.",
            "Suitable for high-throughput screening and repeated experiments.",
        ],
        "limitations": [
            "Cultured cells can drift genetically and phenotypically from the tissue of origin.",
            "Organoids lack vasculature, immune cells and full tissue architecture.",
            "Results depend strongly on medium, matrix and handling, so reproducibility requires care.",
            "Culture does not reproduce whole-organism physiology.",
        ],
        "computational_opportunities": [
            "Growth-curve fitting and doubling-time estimation from cell counts.",
            "Automated confluence and organoid size and shape measurement from images.",
            "Comparing growth rates and treatment responses across conditions.",
            "Recording culture conditions and results reproducibly in the Research Studio.",
        ],
        "cellnexus_module": "Mathematical Lab",
    },
    {
        "id": "flow-cytometry-facs",
        "name": "Flow Cytometry and FACS",
        "category": "Separation & Sorting",
        "principle": (
            "Flow cytometry measures the physical and fluorescent properties "
            "of individual cells as they pass, one by one, in a fluid stream "
            "through a laser beam. Forward scatter reports approximate size, "
            "side scatter reports internal complexity, and fluorescence "
            "reports labelled markers. Fluorescence-activated cell sorting "
            "(FACS) uses these measurements to deflect droplets containing "
            "cells of interest into collection tubes."
        ),
        "mechanism": (
            "Hydrodynamic focusing aligns cells into a single-file stream. "
            "Each cell scatters laser light and emits fluorescence from bound "
            "antibodies or dyes, which detectors record as electronic pulses. "
            "Software plots these measurements so populations can be gated. "
            "For sorting, the stream is broken into droplets, a charge is "
            "applied to droplets of interest, and an electric field deflects "
            "them into the chosen container."
        ),
        "workflow": [
            "Prepare a single-cell suspension and stain it with fluorescent antibodies or dyes, including unstained and single-stain controls.",
            "Set up the cytometer, calibrate detectors and define compensation for spectral overlap.",
            "Acquire data, gating first on cells of interest and excluding debris and doublets.",
            "Analyse population frequencies and fluorescence intensities.",
            "For FACS, define sort gates, collect the sorted populations, and verify purity after sorting.",
        ],
        "information": (
            "Quantitative, single-cell measurements of size, granularity, "
            "surface and intracellular markers, DNA content and viability "
            "across thousands to millions of cells. It reveals population "
            "heterogeneity and the relative abundance of defined cell subsets."
        ),
        "applications": [
            "Immunophenotyping of blood and immune cell populations.",
            "Cell-cycle and apoptosis analysis using DNA and viability dyes.",
            "Isolating rare cell populations, including stem cells, by sorting.",
            "Monitoring responses to treatments at single-cell resolution.",
        ],
        "advantages": [
            "High-throughput, quantitative analysis of large numbers of single cells.",
            "Multiple markers can be measured simultaneously per cell.",
            "FACS physically isolates populations for further experiments.",
            "Objective, statistically robust population measurements.",
        ],
        "limitations": [
            "Requires a single-cell suspension, so spatial and tissue context is lost.",
            "Antibody panels and compensation must be carefully designed and validated.",
            "Sorting can stress cells and reduce viability.",
            "It measures selected markers, not the whole transcriptome or proteome.",
        ],
        "computational_opportunities": [
            "Automated gating, population statistics and reproducibility checks.",
            "Visualisation of high-dimensional cytometry data and cluster comparison.",
            "Quality control of staining, compensation and doublet exclusion.",
            "Storing gating strategies and results with their parameters in the Research Studio.",
        ],
        "cellnexus_module": "Research Studio",
    },
    {
        "id": "cell-fractionation-centrifugation",
        "name": "Cell Fractionation and Centrifugation",
        "category": "Separation & Sorting",
        "principle": (
            "Cell fractionation separates cellular components by their size, "
            "density and shape using centrifugation. Gentle homogenisation "
            "breaks the plasma membrane while leaving organelles largely "
            "intact, and successive spins at increasing speeds pellet "
            "components in order of size and density. Density-gradient "
            "centrifugation can further resolve organelles of similar size "
            "but different density."
        ),
        "mechanism": (
            "A centrifuge applies centrifugal force, expressed as relative "
            "centrifugal force, to particles in suspension. Larger and denser "
            "particles sediment faster and pellet at lower speeds, while "
            "smaller components remain in the supernatant until spun harder. "
            "In a density gradient, particles migrate until they reach a "
            "position where the medium density equals their own, separating "
            "organelles by buoyant density."
        ),
        "workflow": [
            "Harvest cells and homogenise them gently in a buffered, isotonic solution to break membranes without disrupting organelles.",
            "Remove unbroken cells and nuclei with a low-speed spin.",
            "Centrifuge the supernatant at successively higher speeds to pellet mitochondria, lysosomes, membranes and ribosomes.",
            "Use a density gradient where finer separation is needed.",
            "Validate each fraction with marker proteins or enzyme assays and record speeds, times, temperature and rotor details.",
        ],
        "information": (
            "Which organelles and molecules are present in each subcellular "
            "fraction, and therefore where proteins, lipids and activities "
            "are localised within the cell. It provides biochemical evidence "
            "for localisation that complements imaging."
        ),
        "applications": [
            "Isolating nuclei, mitochondria, membranes and other organelles for biochemical study.",
            "Localising a protein or activity to a subcellular compartment.",
            "Preparing enriched fractions for proteomics and enzyme assays.",
            "Studying organelle composition and function.",
        ],
        "advantages": [
            "Yields usable quantities of organelles for biochemical analysis.",
            "Simple in principle and widely applicable across cell types.",
            "Can be combined with gradients for improved purity.",
            "Provides a biochemical complement to imaging-based localisation.",
        ],
        "limitations": [
            "Fractions are rarely completely pure and are often cross-contaminated.",
            "Homogenisation can damage fragile organelles.",
            "Spatial relationships between organelles are lost.",
            "Purity must be checked with markers; results are only as good as the validation.",
        ],
        "computational_opportunities": [
            "Calculating sedimentation conditions and relative centrifugal force from rotor speed and radius.",
            "Recording and comparing fractionation protocols and marker-enrichment results.",
            "Quantitative analysis of marker distribution across fractions.",
            "Linking fractionation results to imaging and molecular data in the Research Studio.",
        ],
        "cellnexus_module": "Research Studio",
    },
    {
        "id": "immunocytochemistry",
        "name": "Immunocytochemistry (ICC)",
        "category": "Molecular & Genomic",
        "principle": (
            "Immunocytochemistry detects a protein of interest in cells using "
            "antibodies that bind it specifically. A primary antibody "
            "recognises the target, and a labelled secondary antibody or a "
            "direct label makes the binding visible, usually by fluorescence "
            "or by an enzyme that produces a coloured product. The result "
            "shows where the protein is located within the cell."
        ),
        "mechanism": (
            "Cells are fixed to preserve structure and permeabilised so "
            "antibodies can enter. Non-specific binding sites are blocked, "
            "the primary antibody is applied, excess is washed away, and a "
            "labelled secondary antibody is applied. In fluorescence ICC the "
            "label is a fluorophore; in chromogenic ICC an enzyme such as "
            "horseradish peroxidase converts a substrate into a visible deposit."
        ),
        "workflow": [
            "Fix and, if needed, permeabilise cells on a slide or coverslip while preserving the target epitope.",
            "Block non-specific binding and apply the primary antibody at a validated dilution and incubation time.",
            "Wash thoroughly and apply the labelled secondary antibody or detection reagent.",
            "Counterstain nuclei or other structures if required and mount the specimen.",
            "Image with appropriate settings and include no-primary-antibody and isotype controls.",
        ],
        "information": (
            "The presence, abundance and subcellular localisation of a "
            "specific protein, and whether it co-localises with other markers. "
            "It can also reveal changes in protein distribution in response "
            "to treatments, differentiation or disease."
        ),
        "applications": [
            "Localising proteins to organelles or cellular compartments.",
            "Confirming expression of cell-type and differentiation markers.",
            "Studying protein relocalisation in response to stimuli.",
            "Diagnostic and research staining of cultured cells and tissue samples.",
        ],
        "advantages": [
            "Highly specific when the antibody is validated.",
            "Preserves spatial information within individual cells.",
            "Can be combined with multiple markers and with fluorescence microscopy.",
            "Applicable to cultured cells and tissue sections.",
        ],
        "limitations": [
            "Results depend entirely on antibody specificity and validation.",
            "Fixation and permeabilisation can alter epitopes or morphology.",
            "Quantification requires careful control of staining and imaging conditions.",
            "It detects the target protein only where the antibody can access it.",
        ],
        "computational_opportunities": [
            "Quantitative fluorescence intensity measurement per cell and per compartment.",
            "Automated segmentation and counting of positive versus negative cells.",
            "Co-localisation analysis with other markers.",
            "Standardised staining and imaging records in the Image Lab and Research Studio.",
        ],
        "cellnexus_module": "Image Lab",
    },
    {
        "id": "fish",
        "name": "Fluorescence In Situ Hybridization (FISH)",
        "category": "Molecular & Genomic",
        "principle": (
            "Fluorescence in situ hybridization detects specific DNA or RNA "
            "sequences inside cells using fluorescently labelled nucleic-acid "
            "probes. The probe hybridises to its complementary target sequence "
            "in the specimen, so the position of the fluorescent signal shows "
            "where that sequence is located. It links sequence information to "
            "cellular and chromosomal context."
        ),
        "mechanism": (
            "Cells or tissue sections are fixed and the DNA is denatured to "
            "make it single-stranded. A labelled probe with a sequence "
            "complementary to the target is applied and allowed to hybridise "
            "under controlled temperature and salt conditions. Unbound probe "
            "is washed away, and the remaining fluorescent signals are imaged "
            "by fluorescence microscopy."
        ),
        "workflow": [
            "Prepare and fix cells or tissue sections on slides, preserving nuclear morphology.",
            "Denature the target DNA and apply the fluorescent probe under hybridisation conditions.",
            "Incubate, then wash under stringency conditions that remove non-specific binding.",
            "Counterstain nuclei and mount the slides.",
            "Image and count signals per nucleus, using appropriate positive and negative controls.",
        ],
        "information": (
            "The presence, copy number and chromosomal location of specific "
            "DNA sequences, and, with RNA probes, the location of specific "
            "transcripts within cells. It can reveal gene amplifications, "
            "deletions, translocations and chromosomal abnormalities in "
            "individual cells."
        ),
        "applications": [
            "Detecting chromosomal abnormalities, gene amplifications and translocations.",
            "Identifying specific chromosomes or genes in interphase nuclei.",
            "Studying gene copy number in cancer and genetic disorders.",
            "Localising RNA transcripts within cells and tissues.",
        ],
        "advantages": [
            "Sequence-specific detection within intact cells, preserving spatial context.",
            "Works on interphase nuclei, not only on dividing cells.",
            "Can detect changes in single cells within a heterogeneous population.",
            "Applicable to cultured cells, tissue sections and clinical samples.",
        ],
        "limitations": [
            "Probe design and hybridisation conditions must be carefully optimised.",
            "Resolution is limited and small sequence changes may not be detected.",
            "Background and non-specific signals can complicate interpretation.",
            "It reports the targeted sequences only, not the whole genome.",
        ],
        "computational_opportunities": [
            "Automated detection and counting of FISH signals per nucleus.",
            "Segmentation of nuclei and measurement of signal intensity and position.",
            "Batch analysis of many fields of view with consistent thresholds.",
            "Linking FISH signal counts to genomic analysis results in the Genomic Lab.",
        ],
        "cellnexus_module": "Genomic Lab",
    },
    {
        "id": "scrna-seq",
        "name": "Single-Cell RNA Sequencing (scRNA-seq)",
        "category": "Molecular & Genomic",
        "principle": (
            "Single-cell RNA sequencing measures gene expression in individual "
            "cells, revealing heterogeneity that bulk RNA sequencing averages "
            "away. Single cells are isolated, their RNA is captured and "
            "converted to cDNA, each cell's molecules are tagged with a "
            "cell barcode, and the pooled library is sequenced. Computational "
            "analysis then reconstructs a gene-by-cell expression matrix."
        ),
        "mechanism": (
            "Cells are partitioned, for example in droplets or wells, so each "
            "cell's RNA is captured separately. Reverse transcription adds a "
            "cell barcode and a unique molecular identifier to each molecule, "
            "allowing reads to be assigned back to their cell of origin and "
            "duplicates to be recognised. After sequencing, reads are aligned "
            "to a reference genome and counted per gene per cell."
        ),
        "workflow": [
            "Prepare a high-quality single-cell suspension with high viability and minimal doublets.",
            "Capture single cells and their RNA using a droplet, well or combinatorial indexing platform.",
            "Reverse-transcribe the RNA, amplify the cDNA and prepare a sequencing library with cell barcodes.",
            "Sequence the library and process the reads into a gene-by-cell count matrix.",
            "Run quality control, normalisation, dimensionality reduction and clustering, treating clusters as exploratory groupings.",
        ],
        "information": (
            "Gene expression profiles for thousands of individual cells, "
            "including which genes are expressed, how variable expression is "
            "across cells, and how cells group by transcriptional similarity. "
            "It can reveal rare cell populations, cell states and candidate "
            "marker genes, subject to validation."
        ),
        "applications": [
            "Characterising cell types and states in tissues and tumours.",
            "Discovering rare cell populations missed by bulk analysis.",
            "Studying development, differentiation and immune responses at single-cell resolution.",
            "Comparing gene expression between conditions or treatments cell by cell.",
        ],
        "advantages": [
            "Single-cell resolution reveals heterogeneity hidden in bulk data.",
            "Can identify rare populations and transitional states.",
            "Unbiased discovery of marker genes and cell groupings.",
            "Scales to thousands of cells in a single experiment.",
        ],
        "limitations": [
            "Data are sparse and noisy, with many genes undetected in a given cell.",
            "Cell dissociation can stress cells and lose spatial information.",
            "Batch effects and technical variation require careful handling.",
            "Clusters are computational groupings, not validated cell types, and need independent confirmation.",
        ],
        "computational_opportunities": [
            "Quality control, filtering, normalisation and highly variable gene selection.",
            "Dimensionality reduction, clustering and visualisation with PCA and UMAP.",
            "Marker gene and differential expression analysis between groups.",
            "Full pipeline support in the Genomic Lab, with parameters recorded for reproducibility.",
        ],
        "cellnexus_module": "Genomic Lab",
    },
]


def get_technique(technique_id):
    """Return the technique dict with the given id, or None if not found."""
    if not technique_id:
        return None
    for technique in TECHNIQUES:
        if technique["id"] == technique_id:
            return technique
    return None


def search_techniques(query=None, category=None):
    """Search techniques by name, principle or applications.

    ``query`` matches case-insensitively against the name, principle and
    application items. ``category`` must be one of the values in
    ``CATEGORIES``; ``None`` or ``"All"`` means no category filter.
    Returns a new list, in the original order.
    """
    query_text = (query or "").strip().lower()
    results = []
    for technique in TECHNIQUES:
        if category and category != "All" and technique["category"] != category:
            continue
        if query_text:
            haystack = " ".join(
                [technique["name"], technique["principle"]]
                + list(technique["applications"])
            ).lower()
            if query_text not in haystack:
                continue
        results.append(technique)
    return results
