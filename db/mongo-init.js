// Script de inicialización de MongoDB.
// Se ejecuta la primera vez que se crea el volumen de datos.

function seedIfEmpty(db, collName, seedDocs) {
  const coll = db.getCollection(collName);
  if (coll.estimatedDocumentCount() === 0) {
    const bulk = coll.initializeUnorderedBulkOp();
    seedDocs.forEach(doc => bulk.insert(doc));
    bulk.execute();
    print(`Seed: insertados ${seedDocs.length} documentos en ${collName}`);
  } else {
    print(`Seed: ${collName} ya contiene datos, se omite.`);
  }
}

const seedRules = [
  {
    tematica: "salud",
    etiqueta: "Salud y clínicas",
    paletas: [
      { nombre: "confianza", colores: ["#0B5FFF", "#FFFFFF", "#E8F1FF"], uso: "principal" }
    ],
    tipografias: [
      { familia: "Roboto", tipo: "sans-serif", pesos: ["400", "700"] }
    ],
    entidadesRequeridas: [
      { tipo: "schema:MedicalOrganization", obligatoria: true },
      { tipo: "schema:Physician", obligatoria: false }
    ],
    umbrales: {
      distanciaColorMax: 0.18,
      contrasteMin: 4.5,
      familiasPermitidas: ["Roboto", "Open Sans", "Lato"],
      maxFamilias: 2
    },
    actualizado: "2026-11-26"
  },
  {
    tematica: "educacion",
    etiqueta: "Educación universitaria",
    paletas: [
      { nombre: "institucional", colores: ["#003366", "#F4A300", "#FFFFFF"], uso: "principal" }
    ],
    tipografias: [
      { familia: "Merriweather", tipo: "serif", pesos: ["400", "700"] }
    ],
    entidadesRequeridas: [
      { tipo: "schema:CollegeOrUniversity", obligatoria: true },
      { tipo: "schema:Course", obligatoria: false }
    ],
    umbrales: {
      distanciaColorMax: 0.20,
      contrasteMin: 4.5,
      familiasPermitidas: ["Merriweather", "Source Sans 3", "Open Sans"],
      maxFamilias: 2
    },
    actualizado: "2026-11-26"
  }
];

seedIfEmpty(db, "ReglasTematicas", seedRules);
