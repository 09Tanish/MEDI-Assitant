// PreventVital 20B: minimal driver for the official HL7 FHIR validator library (org.hl7.fhir.validation 7.0.10).
// Usage: java -cp "lib/*:." Drv [-ig <package.tgz> <recursive>] [<profileUrl>|]<file.json> ...
// Prints one ISSUE line per validator message. No terminology server is used (offline; -tx n/a equivalent).
import org.hl7.fhir.validation.ValidationEngine;
import org.hl7.fhir.model.core.*;
import org.hl7.fhir.model.utilities.formats.FhirFormat;
import java.nio.file.*;
import java.util.*;

public class Drv {
  public static void main(String[] a) throws Exception {
    ValidationEngine ve = new ValidationEngine.ValidationEngineBuilder()
        .withVersion("4.0.1").withCanRunWithoutTerminologyServer(true).withNoTerminologyServer()
        .fromSource("hl7.fhir.r4.core#4.0.1");
    List<String> profiles = new ArrayList<>();
    int i = 0;
    if (a[0].equals("-ig")) { ve.getIgLoader().loadIg(ve.getIgs(), ve.getBinaries(), a[1], Boolean.parseBoolean(a[2])); i = 3; }
    for (; i < a.length; i++) {
      profiles = new ArrayList<>();
      String f = a[i];
      if (f.contains("|")) { profiles.add(f.substring(0, f.indexOf('|'))); f = f.substring(f.indexOf('|') + 1); }
      byte[] b = Files.readAllBytes(Paths.get(f));
      List<org.hl7.fhir.utilities.validation.ValidationMessage> ms = new ArrayList<>();
      ve.validate(b, FhirFormat.JSON, profiles, ms);
      for (org.hl7.fhir.utilities.validation.ValidationMessage m : ms) {
        System.out.println("ISSUE\t" + a[i] + "\t" + m.getLevel().toCode() + "\t" + m.getLocation() + "\t" + m.getMessageId() + "\t" + m.getMessage().replace('\n',' '));
      }
    }
  }
}
