import java.io.File;

import org.semanticweb.HermiT.Reasoner;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.IRI;
import org.semanticweb.owlapi.model.OWLClass;
import org.semanticweb.owlapi.model.OWLDataFactory;
import org.semanticweb.owlapi.model.OWLNamedIndividual;
import org.semanticweb.owlapi.model.OWLObjectProperty;
import org.semanticweb.owlapi.model.OWLOntology;
import org.semanticweb.owlapi.model.OWLOntologyManager;
import org.semanticweb.owlapi.reasoner.OWLReasoner;

/** Reproducible consistency and inference check with HermiT. */
public class ReasonerCheck {
    private static final String BASE = "http://www.semanticweb.org/alaa/ontologies/2026/10/untitled-ontology-5#";

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.out.println("usage: ReasonerCheck <ontology.rdf> [label]");
            return;
        }
        String label = args.length > 1 ? args[1] : "ontology";
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(new File(args[0]));
        OWLDataFactory dataFactory = manager.getOWLDataFactory();
        OWLReasoner reasoner = new Reasoner.ReasonerFactory().createReasoner(ontology);

        System.out.println("=== " + label + " ===");
        boolean consistent = reasoner.isConsistent();
        System.out.println("coherent=" + consistent);
        if (consistent) {
            OWLClass mriExam = dataFactory.getOWLClass(IRI.create(BASE + "MRIExam"));
            for (OWLNamedIndividual individual : ontology.getIndividualsInSignature()) {
                if (reasoner.getInstances(mriExam, false).containsEntity(individual)) {
                    System.out.println("inferred=" + individual.getIRI().getShortForm()
                            + " type MRIExam");
                }
            }
            reportInverse(reasoner, dataFactory, "Appointment001", "bookedBy");
            reportInverse(reasoner, dataFactory, "Invoice001", "paidBy");
            reportInverse(reasoner, dataFactory, "Invoice002", "paidBy");
        }
        reasoner.dispose();
    }

    private static void reportInverse(OWLReasoner reasoner, OWLDataFactory dataFactory,
                                      String individualName, String propertyName) {
        OWLNamedIndividual individual = dataFactory.getOWLNamedIndividual(IRI.create(BASE + individualName));
        OWLObjectProperty property = dataFactory.getOWLObjectProperty(IRI.create(BASE + propertyName));
        StringBuilder values = new StringBuilder();
        reasoner.getObjectPropertyValues(individual, property).getFlattened().forEach(entity ->
                values.append(entity.getIRI().getShortForm()).append(" "));
        System.out.println("inverse=" + individualName + " " + propertyName + " -> "
                + values.toString().trim());
    }
}
