#!/usr/bin/env bash
# Reproduce docs/evaluation/phase20b_fhir_validation.json (Phase 20B). Needs Java 17+, Maven, and network access to
# Maven Central, hl7.org, nrces.in and packages.fhir.org. Synthetic fixture only; nothing is sent anywhere but the
# package downloads. WORK is a scratch directory outside the repository.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
WORK=${WORK:?set WORK to a scratch directory}
mkdir -p "$WORK"/{pkgs,bundles,home,drv}
cp "$REPO/tools/fhir_validation/pom.xml" "$WORK/pom.xml"
(cd "$WORK" && mvn -q -B dependency:copy-dependencies -DoutputDirectory=lib -DincludeScope=runtime)
curl -sfL -o "$WORK/pkgs/hl7.fhir.r4.core.tgz" https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz
curl -sfL -o "$WORK/pkgs/abdm.tgz" https://nrces.in/ndhm/fhir/r4/package.tgz
mkdir -p "$WORK/home/.fhir/packages/hl7.fhir.r4.core#4.0.1"
tar -xzf "$WORK/pkgs/hl7.fhir.r4.core.tgz" -C "$WORK/home/.fhir/packages/hl7.fhir.r4.core#4.0.1"
javac -cp "$WORK/lib/*" -d "$WORK/drv" "$REPO/tools/fhir_validation/Drv.java"
(cd "$REPO" && PYTHONPATH=. python tools/fhir_validation/export_fixture.py "$WORK/bundles")
P=https://nrces.in/ndhm/fhir/r4/StructureDefinition
cd "$WORK"
java -Duser.home="$WORK/home" -cp "lib/*:drv" Drv bundles/internal.json bundles/abdm_shape.json > out_core.txt
args="$P/DocumentBundle|bundles/abdm_shape.json $P/Patient|bundles/abdm_00_Patient.json"
args="$args $P/DocumentReference|bundles/abdm_02_DocumentReference.json"
for i in 03 04 05 06 07; do args="$args $P/Observation|bundles/abdm_${i}_Observation.json"; done
args="$args $P/DiagnosticReportLab|bundles/abdm_08_DiagnosticReport.json $P/Condition|bundles/abdm_10_Condition.json"
# shellcheck disable=SC2086
java -Duser.home="$WORK/home" -cp "lib/*:drv" Drv -ig pkgs/abdm.tgz true $args > out_abdm.txt
echo "wrote $WORK/out_core.txt and $WORK/out_abdm.txt"
