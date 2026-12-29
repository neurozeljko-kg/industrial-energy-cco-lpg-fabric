package com.industrial.owlapi;

import java.io.File;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.IRI;
import org.semanticweb.owlapi.model.OWLClass;
import org.semanticweb.owlapi.model.OWLOntology;
import org.semanticweb.owlapi.model.OWLOntologyCreationException;
import org.semanticweb.owlapi.model.OWLOntologyManager;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.profiles.OWLProfileReport;
import org.semanticweb.owlapi.profiles.OWLProfileViolation;
import org.semanticweb.owlapi.reasoner.InferenceType;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;
import org.semanticweb.owlapi.util.SimpleIRIMapper;

/**
 * Offline OWL API 5.1.x + HermiT validator (Java 8 bytecode compatible).
 *
 * Verifies:
 *   1. Core ontologies load offline via SimpleIRIMapper.
 *   2. OWL 2 DL profile hygiene inspection.
 *   3. HermiT consistency and zero unsatisfiable classes.
 *   4. Every negative fixture in tests/owl-negative/neg_*.ttl is proven inconsistent.
 */
public final class OwlValidatorApp {

    private static final String BASE_IRI =
        "https://neurozeljko-kg.github.io/industrial-energy-cco-lpg-fabric/ontology/";

    private OwlValidatorApp() {
    }

    private static Map<String, File> buildOntologyMap(File repoRoot) {
        Map<String, File> map = new LinkedHashMap<String, File>();
        map.put(BASE_IRI + "bfo_cco_iof_digital_twin",
            new File(repoRoot, "ontology/bfo_cco_iof_digital_twin.ttl"));
        map.put(BASE_IRI + "ssn_sosa_esg_energy",
            new File(repoRoot, "ontology/ssn_sosa_esg_energy.ttl"));
        map.put(BASE_IRI + "maintenance_esg_taxonomy",
            new File(repoRoot, "ontology/maintenance_esg_taxonomy.skos.ttl"));
        return map;
    }

    private static OWLOntologyManager createMappedManager(Map<String, File> ontologyMap) {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        for (Map.Entry<String, File> entry : ontologyMap.entrySet()) {
            manager.getIRIMappers().add(
                new SimpleIRIMapper(IRI.create(entry.getKey()), IRI.create(entry.getValue()))
            );
        }
        return manager;
    }

    private static boolean validateCoreOntology(
        String label,
        File file,
        Map<String, File> ontologyMap,
        OWLReasonerFactory reasonerFactory
    ) throws OWLOntologyCreationException {
        OWLOntologyManager manager = createMappedManager(ontologyMap);
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(file);

        OWL2DLProfile profile = new OWL2DLProfile();
        OWLProfileReport report = profile.checkOntology(ontology);
        List<OWLProfileViolation> violations = report.getViolations();
        if (report.isInProfile()) {
            System.out.println("  [PASS] OWL 2 DL profile clean: " + label);
        } else {
            System.out.println("  [WARN] OWL 2 DL profile reported "
                + violations.size() + " notice(s) for " + label + ":");
            for (int i = 0; i < Math.min(violations.size(), 5); i++) {
                System.out.println("         - " + violations.get(i));
            }
        }

        OWLReasoner reasoner = reasonerFactory.createReasoner(ontology);
        try {
            boolean consistent = reasoner.isConsistent();
            if (!consistent) {
                System.err.println("  [FAIL] Ontology inconsistent under HermiT: " + label);
                return false;
            }
            reasoner.precomputeInferences(InferenceType.CLASS_HIERARCHY);
            Set<OWLClass> unsatisfiable = reasoner.getUnsatisfiableClasses().getEntitiesMinusBottom();
            if (!unsatisfiable.isEmpty()) {
                System.err.println("  [FAIL] Unsatisfiable classes in " + label + ": " + unsatisfiable);
                return false;
            }
            System.out.println("  [PASS] HermiT consistent & 0 unsatisfiable classes: "
                + label + " (axioms=" + ontology.getAxiomCount()
                + ", classes=" + ontology.getClassesInSignature(true).size() + ")");
            return true;
        } finally {
            reasoner.dispose();
        }
    }

    private static boolean validateNegativeFixture(
        File fixtureFile,
        Map<String, File> ontologyMap,
        OWLReasonerFactory reasonerFactory
    ) throws OWLOntologyCreationException {
        OWLOntologyManager manager = createMappedManager(ontologyMap);
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(fixtureFile);
        OWLReasoner reasoner = reasonerFactory.createReasoner(ontology);
        try {
            boolean consistent = reasoner.isConsistent();
            if (consistent) {
                System.err.println("  [FAIL] Negative fixture unexpectedly CONSISTENT: "
                    + fixtureFile.getName());
                return false;
            }
            System.out.println("  [PASS] Negative fixture proven INCONSISTENT: "
                + fixtureFile.getName());
            return true;
        } finally {
            reasoner.dispose();
        }
    }

    public static void main(String[] args) throws Exception {
        File repoRoot = new File(args.length > 0 ? args[0] : "../..").getCanonicalFile();
        System.out.println("=== JAVA OWL API + HERMIT VALIDATOR ===");
        System.out.println("Repo root: " + repoRoot.getAbsolutePath());

        Map<String, File> ontologyMap = buildOntologyMap(repoRoot);
        for (Map.Entry<String, File> entry : ontologyMap.entrySet()) {
            if (!entry.getValue().isFile()) {
                System.err.println("  [FAIL] Missing ontology file: " + entry.getValue());
                System.exit(1);
            }
        }

        OWLReasonerFactory reasonerFactory = new ReasonerFactory();
        int failures = 0;

        for (Map.Entry<String, File> entry : ontologyMap.entrySet()) {
            if (!validateCoreOntology(entry.getValue().getName(), entry.getValue(),
                ontologyMap, reasonerFactory)) {
                failures++;
            }
        }

        File negDir = new File(repoRoot, "tests/owl-negative");
        File[] negFiles = negDir.listFiles();
        if (negFiles == null) {
            System.err.println("  [FAIL] Cannot list tests/owl-negative directory.");
            System.exit(1);
        }
        Arrays.sort(negFiles, new Comparator<File>() {
            @Override
            public int compare(File a, File b) {
                return a.getName().compareTo(b.getName());
            }
        });

        int negChecked = 0;
        for (File nf : negFiles) {
            if (nf.isFile() && nf.getName().startsWith("neg_") && nf.getName().endsWith(".ttl")) {
                negChecked++;
                if (!validateNegativeFixture(nf, ontologyMap, reasonerFactory)) {
                    failures++;
                }
            }
        }

        if (negChecked == 0) {
            System.err.println("  [FAIL] No neg_*.ttl fixtures found.");
            failures++;
        }

        if (failures > 0) {
            System.err.println("=== OWL API VALIDATION FAILED (" + failures + " error(s)) ===");
            System.exit(1);
        }
        System.out.println("=== OWL API VALIDATION COMPLETE: ALL PASS ("
            + ontologyMap.size() + " core + " + negChecked + " negative fixtures) ===");
    }
}