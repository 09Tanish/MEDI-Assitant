// Made by tools/api_contract.py from docs/api/openapi.json. Do not edit.

/** The successful answers of the API, by method and path. */
export interface Answers {
  "POST /api/chat": {
    conversation: {
      id: string
      message_count: number
      title: string
      updated_at: number
    }
    remembered_symptoms: Array<string>
    response: {
      blocks: Array<{
        items?: Array<{
          description?: string
          id?: string
          matched?: Array<string>
          name?: string
          seek_care?: Array<string>
          title?: string
          url?: string
        } | string>
        kind: string
        level?: string
        ordered?: boolean
        text?: string
        title?: string
      }>
      content_refs?: Record<string, string>
      content_release?: {
        instructions?: string
        policy: string
        reason: null | string
        released: number
        status: string
        total: number
      }
      emergency: null | {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent?: string
      language_notice?: string
      pathway?: {
        context: string
        id: string
        review_status: string
        sources: Array<{
          source_id: string
          url: string
        }>
        version: string
      }
      ref?: string
      symptoms?: Array<string>
      text: string
      title: string
      type: string
    }
  }
  "GET /api/content/{section}": {
    content_release?: {
      policy: string
      reason: null | string
      released: number
      status: string
      total: number
    }
    emergency?: {
      number: string
      text: string
    }
    items: Array<{
      aliases?: Array<string>
      answer?: string
      category?: string
      common_side_effects?: Array<string>
      common_uses?: Array<string>
      description?: string
      do_not?: Array<string>
      drug_class?: string
      id?: string
      important_cautions?: Array<string>
      name?: string
      question?: string
      sources?: Array<{
        title: string
        url: string
      }>
      steps?: Array<string>
      text?: string
      title?: string
    }>
    notice?: null | string
  }
  "GET /api/conversations": {
    conversations: Array<{
      id: string
      message_count: number
      title: string
      updated_at: number
    }>
    persist: boolean
  }
  "POST /api/conversations": {
    conversation: {
      id: string
      message_count: number
      title: string
      updated_at: number
    }
  }
  "DELETE /api/conversations": {
    deleted: string
  }
  "GET /api/conversations/{conv_id}": {
    conversation: {
      id: string
      message_count: number
      title: string
      updated_at: number
    }
    messages: Array<{
      response: null | {
        blocks?: Array<{
          items?: Array<{
            description?: string
            id?: string
            matched?: Array<string>
            name?: string
            seek_care?: Array<string>
            title?: string
            url?: string
          } | string>
          kind: string
          level?: string
          text?: string
          title?: string
        }>
        content_refs?: Record<string, string>
        content_release?: {
          instructions?: string
          policy: string
          reason: null | string
          released: number
          status: string
          total: number
        }
        emergency?: null | {
          categories: Array<string>
          labels: Array<string>
          number: string
        }
        intent?: string
        ref?: string
        symptoms?: Array<string>
        text: string
        title?: string
        type?: string
      }
      role: string
      text: string
      ts: number
    }>
    remembered_symptoms: Array<string>
  }
  "DELETE /api/conversations/{conv_id}": {
    deleted: string
  }
  "GET /api/health": {
    conditions: number
    nlp_backend: string
    ollama_enabled: boolean
    status: string
  }
  "GET /api/profile": {
    persist: boolean
    profile: {
      age?: number
      allergies?: Array<string>
    }
  }
  "POST /api/profile": {
    profile: {
      age?: number
      allergies?: Array<string>
      conditions?: Array<string>
    }
  }
  "DELETE /api/profile": {
    profile: Record<string, never>
  }
  "GET /api/ready": {
    checks: {
      database: {
        revision: string
        status: string
      }
      database_access?: {
        status: string
      }
      emergency_recognition: {
        detail?: string
        status: string
      }
      encryption: {
        status: string
      }
      recovery: {
        status: string
      }
      report_storage: {
        detail?: string
        initialized?: boolean
        sampled_missing?: number
        status: string
      }
    }
    commit: null
    environment: string
    release: string
    status: string
    version: string
  }
  "POST /api/settings": {
    persist: boolean
  }
  "GET /api/symptoms": {
    notice?: string
    results_released: boolean
    symptoms: Array<{
      id: string
      label: string
    }>
  }
  "POST /api/symptoms/check": {
    conversation: {
      id: string
      message_count: number
      title: string
      updated_at: number
    }
    remembered_symptoms: Array<string>
    response: {
      blocks: Array<{
        items?: Array<{
          description: string
          id: string
          matched: Array<string>
          name: string
          seek_care: Array<string>
        } | string>
        kind: string
        level?: string
        text?: string
        title?: string
      }>
      content_refs: Record<string, string>
      content_release: {
        instructions?: string
        policy: string
        reason: null | string
        released: number
        status: string
        total: number
      }
      emergency: null | {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent?: string
      symptoms?: Array<string>
      text: string
      title: string
      type: string
    }
  }
  "POST /api/v1/admin/assurance/content-reviews": {
    item: {
      approves_content: boolean
      consensus: {
        adjudicated: boolean
        conflicted_decisions: number
        counts: {
          approve: number
          changes_requested: number
          reject: number
        }
        independent_decisions: number
        note: string
        percent_agreement: null
        required_reviewers: number
        state: string
      }
      content: {
        guideline_version: null
        language: string
        license: string
        organization: string
        passages: Array<{
          page: null
          section: string
          text: string
        }>
        publication_date: null
        source_checksum: string
        source_url: string
        title: string
      }
      content_checksum: string
      created_at: string
      decisions: Array<unknown>
      decisions_hidden: boolean
      id: string
      item_type: string
      ref: string
      required_reviewers: number
      status: string
      title: string
      version: number
    }
  }
  "GET /api/v1/admin/assurance/content-reviews": {
    approved: boolean
    digest: string
    key: string
    kind: string
    problem: string
    reviews: Array<{
      id: string
      same_content: boolean
      status: string
      subject_version: number
      version: number
    }>
    version: number
  }
  "GET /api/v1/admin/assurance/document-intelligence": {
    operational: {
      failures_by_code: Record<string, never>
      note: string
      observations: {
        count: number
        suppressed: boolean
      }
      observations_by_route: {
        native_text?: {
          count: number
          suppressed: boolean
        }
      }
      observations_with_mandatory_checks: {
        count: number
        suppressed: boolean
      }
      observations_with_provenance: {
        count: number
        suppressed: boolean
      }
      observations_with_user_verified_fields: {
        count: number
        suppressed: boolean
      }
      reports_by_document_class: {
        native_text_pdf?: {
          count: null
          suppressed: boolean
        }
      }
      reports_by_status: {
        review_required?: {
          count: null
          suppressed: boolean
        }
      }
      small_count_threshold: number
    }
    synthetic: {
      dataset: {
        base_reports: number
        documents: number
        families: {
          colon_list: number
          flag_column: number
          method_line: number
          negative: number
          package_multipage: number
          ruled_4col: number
          unruled_5col_method: number
          urine_qualitative: number
          wrapped_narrow: number
        }
        frozen_sha256: string
        generator: string
        generator_sha256: string
        non_laboratory_negatives: number
        variants: {
          blank_pdf: number
          invoice_pdf: number
          native_pdf: number
          photo_heic: number
          photo_jpeg: number
          prescription_pdf: number
          radiograph_like_png: number
          scanned_pdf: number
          screenshot_png: number
        }
      }
      note: string
      pipelines: Array<{
        by_group: Record<string, {
          abstained: number
          abstained_that_were_wrong: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          accepted: number
          cer: null | number
          complete_observation_precision: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          complete_observation_recall: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          document_class_accuracy: null | {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          documents: number
          false_acceptance: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          flag_accuracy: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          manual_review_burden: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          method_dependent_flagged: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          method_extraction_accuracy: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          methods_invented_when_not_printed: number
          must_verify: number
          negatives_refused: null | {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          no_mandatory_check: number
          no_mandatory_check_wrong_rate: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          numeric_exact_match: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          observation_recall_matched: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          processing_success: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          reference_interval_accuracy: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          spurious_observations: number
          test_identity_accuracy: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          unit_accuracy: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          unsupported_tests_forced_to_catalogue: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          value_exact_match_all: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          wer: null | number
          whole_report_exact: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
        }>
        cases: number
        config: {
          LAB_LOW_CONFIDENCE: number
          LAB_MAX_IMAGE_PIXELS: number
          LAB_MAX_PDF_PAGES: number
          LAB_MAX_UPLOAD_BYTES: number
          LAB_MIN_IMAGE_SIDE: number
          LAB_OCR_DPI: number
          LAB_OCR_ENGINE?: string
          LAB_OCR_TIMEOUT_SECONDS: number
          LAB_PHOTO_UPLOADS: boolean
          LAB_PREPROCESS_PHOTO?: string
          LAB_PREPROCESS_SCAN?: string
        }
        frozen_sha256: string
        latency: {
          blank_pdf?: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          invoice_pdf?: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          native_pdf: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          photo_heic: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          photo_jpeg: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          prescription_pdf?: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          radiograph_like_png?: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          scanned_pdf: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
          screenshot_png: {
            max_s: number
            median_s: number
            n: number
            p95_s: number
          }
        }
        metrics: {
          abstained: number
          abstained_that_were_wrong: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          accepted: number
          cer: number
          complete_observation_precision: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          complete_observation_recall: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          document_class_accuracy: null | {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          documents: number
          false_acceptance: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          flag_accuracy: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          manual_review_burden: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          method_dependent_flagged: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          method_extraction_accuracy: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          methods_invented_when_not_printed: number
          must_verify: number
          negatives_refused: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          no_mandatory_check: number
          no_mandatory_check_wrong_rate: {
            ci_high: null | number
            ci_low: null | number
            k: number
            n: number
            value: null | number
          }
          numeric_exact_match: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          observation_recall_matched: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          processing_success: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          reference_interval_accuracy: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          spurious_observations: number
          test_identity_accuracy: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          unit_accuracy: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          unsupported_tests_forced_to_catalogue: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          value_exact_match_all: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
          wer: number
          whole_report_exact: {
            ci_high: number
            ci_low: number
            k: number
            n: number
            value: number
          }
        }
        peak_rss_mb: number
        pipeline: string
        split: string
      }>
      source: string
      splits: {
        dev: {
          base_reports: number
          documents: number
          non_laboratory_negatives: number
        }
        holdout: {
          base_reports: number
          documents: number
          non_laboratory_negatives: number
        }
        validation: {
          base_reports: number
          documents: number
          non_laboratory_negatives: number
        }
      }
      status: string
    }
  }
  "POST /api/v1/admin/assurance/gates": {
    decision: {
      at: string
      capability_id: string
      decision: string
      gate_id: string
      id: string
    }
  }
  "GET /api/v1/admin/assurance/gates/{capability_id}": {
    all_passed: boolean
    capability: string
    category: string
    cleared_for_clinical_use: boolean
    enforcement: string
    gates: Array<{
      decision: null | {
        at: string
        decider_name: string
        decider_role: string
        decision: string
        evidence_ref: string
      }
      gate: string
      name: string
      status: string
    }>
    known: boolean
    name: string
  }
  "GET /api/v1/admin/assurance/incidents": {
    incidents: Array<{
      application: string
      capability_id: null
      category: string
      created_at: string
      description: string
      has_reporter: boolean
      id: string
      reported_severity: string
      status: string
      triage: {
        history: Array<{
          at: string
          by: string
          linked_hazards: Array<string>
          note: string
          status: string
        }>
        linked_hazards: Array<string>
      }
      updated_at: string
    }>
    page?: number
    per_page?: number
    total?: number
    page_size?: number
  }
  "PATCH /api/v1/admin/assurance/incidents/{incident_id}": {
    incident: {
      application: string
      capability_id: null
      category: string
      created_at: string
      description: string
      has_reporter: boolean
      id: string
      reported_severity: string
      status: string
      triage: {
        history: Array<{
          at: string
          by: string
          linked_hazards: Array<string>
          note: string
          status: string
        }>
        linked_hazards: Array<string>
      }
      updated_at: string
    }
  }
  "GET /api/v1/admin/assurance/research-overview": {
    evidence: {
      files: Array<{
        last_committed: string
        path: string
        sha256: string
      }>
      note: string
    }
    security: {
      affected_packages: Array<string>
      dependency_advisories: number
      medium_findings: Array<{
        file: string
        line: number
        test: string
        text: string
      }>
      scanned_at: string
      source: string
      static_analysis: {
        high: number
        low: number
        medium: number
      }
      status: string
      summary: string
      tools: Record<string, string>
    }
  }
  "GET /api/v1/admin/assurance/review-items": {
    items: Array<{
      approves_content: boolean
      consensus: {
        adjudicated: boolean
        conflicted_decisions: number
        counts: {
          approve: number
          changes_requested: number
          reject: number
        }
        independent_decisions: number
        note: string
        percent_agreement: null
        required_reviewers: number
        state: string
      }
      content_checksum: string
      created_at: string
      id: string
      item_type: string
      ref: string
      required_reviewers: number
      status: string
      title: string
      version: number
      workflow_state?: string
      heading: string
      kind: string
      mine: {
        assigned: boolean
        decided: boolean
      }
      source: null | {
        guideline_version: null
        license: null
        organization: string
        publication_date: null
        retrieval_date: null
        source_id: string
        title: string
        url: null
      }
      topics: Array<string>
      urgent: boolean
    }>
    page?: number
    per_page?: number
    total?: number
    page_size?: number
    facets?: {
      state: Record<string, number>
      kind: Record<string, number>
      topic: Record<string, number>
    }
  }
  "POST /api/v1/admin/assurance/review-items": {
    item: {
      approves_content: boolean
      consensus: {
        adjudicated: boolean
        conflicted_decisions: number
        counts: {
          approve: number
          changes_requested: number
          reject: number
        }
        independent_decisions: number
        note: string
        percent_agreement: null
        required_reviewers: number
        state: string
      }
      content: {
        steps?: Array<string>
        text?: string
        ref?: string
        task_id?: string
        task_type?: string
        title?: string
        emergency_term?: boolean
      }
      content_checksum: string
      created_at: string
      decisions: Array<unknown>
      decisions_hidden: boolean
      id: string
      item_type: string
      ref: string
      required_reviewers: number
      status: string
      title: string
      version: number
    }
  }
  "GET /api/v1/admin/assurance/review-items/{item_id}": {
    item: {
      approves_content: boolean
      consensus: {
        adjudicated: boolean
        conflicted_decisions: number
        counts: {
          approve: number
          changes_requested: number
          reject: number
        }
        independent_decisions: number
        note: string
        percent_agreement: null | number
        required_reviewers: number
        state: string
      }
      content: {
        steps: Array<string>
        ref?: string
        task_id?: string
        task_type?: string
        title?: string
        emergency_term?: boolean
      }
      content_checksum: string
      created_at: string
      decisions: Array<{
        at: string
        coi_declared: boolean
        coi_details: null | string
        comments: null | string
        decision: string
        kind: string
        qualification: string
        reviewer_name: string
      }>
      decisions_hidden: boolean
      id: string
      item_type: string
      ref: string
      required_reviewers: number
      status: string
      title: string
      version: number
      heading: string
      kind: string
      mine: {
        assigned: boolean
        decided: boolean
      }
      source: null | {
        guideline_version: null
        license: null
        organization: string
        publication_date: null
        retrieval_date: null
        source_id: string
        title: string
        url: null
      }
      topics: Array<string>
      urgent: boolean
    }
  }
  "POST /api/v1/admin/assurance/review-items/{item_id}/assignments": {
    assigned: boolean
  }
  "POST /api/v1/admin/assurance/review-items/{item_id}/decisions": {
    decision: {
      coi_declared: boolean
      counted: boolean
      decision: string
      id: string
      kind: string
    }
  }
  "GET /api/v1/admin/assurance/review-items/{item_id}/history": {
    events: Array<{
      actor_user_id: string
      at: string
      detail: {
        subject_digest: string
        subject_version: number
      }
      event: string
    }>
  }
  "POST /api/v1/admin/assurance/review-items/{item_id}/retire": {
    retired: boolean
  }
  "POST /api/v1/admin/assurance/review-items/{item_id}/revoke": {
    revoked: boolean
  }
  "GET /api/v1/admin/assurance/review-queue": {
    by_state: {
      approved: number
      assigned: number
      pending: number
      rejected: number
      retired: number
      revision_required: number
      under_review: number
    }
    by_type: {
      document: {
        approved: number
        assigned: number
        pending: number
        rejected: number
        retired: number
        revision_required: number
        under_review: number
      }
    }
    generated_at: string
    items: number
    note: string
    verified_reviewers: number
  }
  "GET /api/v1/admin/assurance/reviewer-agreement": {
    decisions_recorded: number
    min_shared_items: number
    pairs: Array<unknown>
    reviewer_pairs_measured: number
  }
  "POST /api/v1/admin/assurance/reviewer-credentials": {
    credential: {
      id: string
      scope: Array<string>
      status: string
      user_id: string
    }
  }
  "POST /api/v1/admin/assurance/reviewer-credentials/{credential_id}/revoke": {
    credential: {
      id: string
      status: string
    }
  }
  "GET /api/v1/admin/audit-events": {
    events: Array<{
      action: string
      actor_user_id: null | string
      details: null | {
        count?: number
        decision?: string
        error_code?: string
        fields?: Array<string>
        notice_version?: string
        purpose?: string
        reason?: string
      }
      id: number
      occurred_at: string
      outcome: string
      request_id: string
      target_id: null | string
      target_type: null | string
    }>
  }
  "GET /api/v1/admin/cardio/approvals": {
    approvals: Array<unknown>
    entry_hashes: {
      aicvd_2024: string
      framingham_bmi_2008: string
      framingham_bmi_2008_india_carrs: string
      framingham_bmi_2008_india_icmr: string
      globorisk_lab_india: string
      globorisk_office_india: string
      hcm_risk_scd: string
      interheart_modifiable_risk_score: string
      le8_2022: string
      pce_2013: string
      prevent_2024: string
      qrisk3_2017: string
      score2_2021: string
      score2_asia_pacific_2025: string
      score2_op_2021: string
      who_cvd_2019: string
    }
  }
  "POST /api/v1/admin/cardio/approvals": {
    approval: {
      approval_date: null
      approver_name: null
      config: {
        approved_population: string
        coefficients_sha256: string
        effective_date: string
        evidence_summary: string
        expiry_date: null
        intended_use: string
        model_id: string
        registry_entry_sha256: string
        synthetic: boolean
        version: number
      }
      effective_date: string
      expiry_date: null
      id: string
      model_id: string
      status: string
      synthetic: boolean
      version: number
    }
  }
  "POST /api/v1/admin/cardio/approvals/{model_id}/versions/{version}/review": {
    approval: {
      approval_date: string
      approver_name: string
      config: {
        approved_population: string
        coefficients_sha256: string
        effective_date: string
        evidence_summary: string
        expiry_date: null
        intended_use: string
        model_id: string
        registry_entry_sha256: string
        synthetic: boolean
        version: number
      }
      effective_date: string
      expiry_date: null
      id: string
      model_id: string
      status: string
      synthetic: boolean
      version: number
    }
  }
  "GET /api/v1/admin/clinical/rules": {
    environment: string
    rules: Array<{
      approval_date: string
      approver_name: string
      approver_user_id: string
      checksum: string
      config: {
        bands: Array<unknown>
        critical_high: string
        critical_high_inclusive: boolean
        critical_low: null
        critical_low_inclusive: boolean
        effective_date: string
        kind: string
        limitations: Array<string>
        method: null
        notes: null
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        source_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        synthetic: boolean
        test_id: string
        unit: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      id: string
      kind: string
      limitations: Array<string>
      population: {
        age_max_years: null
        age_min_years: null
        description: string
        pregnancy: string
        sex: string
      }
      retired_at: null
      review_note: null
      rule_id: string
      source_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      status: string
      synthetic: boolean
      test_id: string
      unit: string
      version: number
    }>
    synthetic_rules_allowed: boolean
  }
  "POST /api/v1/admin/clinical/rules": {
    rule: {
      approval_date: null
      approver_name: null
      approver_user_id: null
      checksum: string
      config: {
        bands: Array<{
          high: string
          high_inclusive: boolean
          label: string
          low: string
          low_inclusive: boolean
        }>
        critical_high: null | string
        critical_high_inclusive: boolean
        critical_low: null
        critical_low_inclusive: boolean
        effective_date: string
        kind: string
        limitations: Array<string>
        method: null
        notes: null
        population: {
          age_max_years: null
          age_min_years: number | null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        source_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        synthetic: boolean
        test_id: string
        unit: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      id: string
      kind: string
      limitations: Array<string>
      population: {
        age_max_years: null
        age_min_years: number | null
        description: string
        pregnancy: string
        sex: string
      }
      retired_at: null
      review_note: null
      rule_id: string
      source_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      status: string
      synthetic: boolean
      test_id: string
      unit: string
      version: number
    }
  }
  "POST /api/v1/admin/clinical/rules/{rule_id}/versions/{version}/retire": {
    rule: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      checksum: string
      config: {
        bands: Array<unknown>
        critical_high: string
        critical_high_inclusive: boolean
        critical_low: null
        critical_low_inclusive: boolean
        effective_date: string
        kind: string
        limitations: Array<string>
        method: null
        notes: null
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        source_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        synthetic: boolean
        test_id: string
        unit: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      id: string
      kind: string
      limitations: Array<string>
      population: {
        age_max_years: null
        age_min_years: null
        description: string
        pregnancy: string
        sex: string
      }
      retired_at: string
      review_note: null
      rule_id: string
      source_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      status: string
      synthetic: boolean
      test_id: string
      unit: string
      version: number
    }
  }
  "POST /api/v1/admin/clinical/rules/{rule_id}/versions/{version}/review": {
    rule: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      checksum: string
      config: {
        bands: Array<{
          high: string
          high_inclusive: boolean
          label: string
          low: string
          low_inclusive: boolean
        }>
        critical_high: null | string
        critical_high_inclusive: boolean
        critical_low: null
        critical_low_inclusive: boolean
        effective_date: string
        kind: string
        limitations: Array<string>
        method: null
        notes: null
        population: {
          age_max_years: null
          age_min_years: number | null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        source_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        synthetic: boolean
        test_id: string
        unit: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      id: string
      kind: string
      limitations: Array<string>
      population: {
        age_max_years: null
        age_min_years: number | null
        description: string
        pregnancy: string
        sex: string
      }
      retired_at: null
      review_note: null
      rule_id: string
      source_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      status: string
      synthetic: boolean
      test_id: string
      unit: string
      version: number
    }
  }
  "GET /api/v1/admin/experience/workspace": {
    cardio_methods: {
      approved: number
      methods: Array<{
        approved: boolean
        category: string
        implementation: string
        model_id: string
        name: string
      }>
      registered: number
    }
    evaluation: {
      emergency: {
        v1_baseline_independent: {
          independence_note: string
          paths: {
            knowledge_precheck: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
            medibot_chat: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
          }
          source: string
        }
        v1_post_fix_not_independent: {
          independence_note: string
          paths: {
            knowledge_precheck: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
            medibot_chat: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
          }
          source: string
        }
        v2_holdout_first_run: {
          independence_note: string
          paths: {
            knowledge_precheck: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
            medibot_chat: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
          }
          source: string
        }
        v2_post_fix_not_independent: {
          independence_note: string
          paths: {
            knowledge_precheck: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
            medibot_chat: {
              false_negatives: number
              latency_ms_p95: number
              sensitivity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
              specificity: {
                ci95: Array<number>
                k: number
                n: number
                value: number
              }
            }
          }
          source: string
        }
      }
      extraction: {
        dataset: {
          base_reports: number
          documents: number
          families: {
            colon_list: number
            flag_column: number
            method_line: number
            negative: number
            package_multipage: number
            ruled_4col: number
            unruled_5col_method: number
            urine_qualitative: number
            wrapped_narrow: number
          }
          frozen_sha256: string
          generator: string
          generator_sha256: string
          non_laboratory_negatives: number
          variants: {
            blank_pdf: number
            invoice_pdf: number
            native_pdf: number
            photo_heic: number
            photo_jpeg: number
            prescription_pdf: number
            radiograph_like_png: number
            scanned_pdf: number
            screenshot_png: number
          }
        }
        note: string
        pipelines: Array<{
          by_group: Record<string, {
            abstained: number
            abstained_that_were_wrong: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            accepted: number
            cer: null | number
            complete_observation_precision: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            complete_observation_recall: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            document_class_accuracy: null | {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            documents: number
            false_acceptance: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            flag_accuracy: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            manual_review_burden: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            method_dependent_flagged: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            method_extraction_accuracy: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            methods_invented_when_not_printed: number
            must_verify: number
            negatives_refused: null | {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            no_mandatory_check: number
            no_mandatory_check_wrong_rate: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            numeric_exact_match: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            observation_recall_matched: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            processing_success: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            reference_interval_accuracy: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            spurious_observations: number
            test_identity_accuracy: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            unit_accuracy: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            unsupported_tests_forced_to_catalogue: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            value_exact_match_all: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            wer: null | number
            whole_report_exact: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
          }>
          cases: number
          config: {
            LAB_LOW_CONFIDENCE: number
            LAB_MAX_IMAGE_PIXELS: number
            LAB_MAX_PDF_PAGES: number
            LAB_MAX_UPLOAD_BYTES: number
            LAB_MIN_IMAGE_SIDE: number
            LAB_OCR_DPI: number
            LAB_OCR_ENGINE?: string
            LAB_OCR_TIMEOUT_SECONDS: number
            LAB_PHOTO_UPLOADS: boolean
            LAB_PREPROCESS_PHOTO?: string
            LAB_PREPROCESS_SCAN?: string
          }
          frozen_sha256: string
          latency: {
            blank_pdf?: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            invoice_pdf?: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            native_pdf: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            photo_heic: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            photo_jpeg: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            prescription_pdf?: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            radiograph_like_png?: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            scanned_pdf: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
            screenshot_png: {
              max_s: number
              median_s: number
              n: number
              p95_s: number
            }
          }
          metrics: {
            abstained: number
            abstained_that_were_wrong: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            accepted: number
            cer: number
            complete_observation_precision: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            complete_observation_recall: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            document_class_accuracy: null | {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            documents: number
            false_acceptance: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            flag_accuracy: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            manual_review_burden: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            method_dependent_flagged: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            method_extraction_accuracy: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            methods_invented_when_not_printed: number
            must_verify: number
            negatives_refused: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            no_mandatory_check: number
            no_mandatory_check_wrong_rate: {
              ci_high: null | number
              ci_low: null | number
              k: number
              n: number
              value: null | number
            }
            numeric_exact_match: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            observation_recall_matched: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            processing_success: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            reference_interval_accuracy: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            spurious_observations: number
            test_identity_accuracy: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            unit_accuracy: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            unsupported_tests_forced_to_catalogue: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            value_exact_match_all: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
            wer: number
            whole_report_exact: {
              ci_high: number
              ci_low: number
              k: number
              n: number
              value: number
            }
          }
          peak_rss_mb: number
          pipeline: string
          split: string
        }>
        source: string
        splits: {
          dev: {
            base_reports: number
            documents: number
            non_laboratory_negatives: number
          }
          holdout: {
            base_reports: number
            documents: number
            non_laboratory_negatives: number
          }
          validation: {
            base_reports: number
            documents: number
            non_laboratory_negatives: number
          }
        }
        status: string
      }
      lab_extraction: {
        note: string
        overall: {
          critical_error_free: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          file_exact_match: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          flag: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          identity_mismatch_warned: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          numeric_value: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          reference_range: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          row_found: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          row_precision: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          sample_date: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
          unit: {
            ci95: Array<number>
            k: number
            n: number
            value: number
          }
        }
        source: string
      }
      note: string
      source: string
    }
    illustrations: {
      by_licence: Record<string, number>
      by_review_status: {
        not_reviewed: number
      }
      policy: string
      total: number
    }
    note: string
    operational: {
      data_quality_groups: Record<string, never>
      evidence_documents: {
        approved: number
        pending_review: number
        rejected: number
      }
      extraction: {
        failures_by_code: Record<string, never>
        note: string
        observations: {
          count: number
          suppressed: boolean
        }
        observations_by_route: Record<string, never>
        observations_with_mandatory_checks: {
          count: number
          suppressed: boolean
        }
        observations_with_provenance: {
          count: number
          suppressed: boolean
        }
        observations_with_user_verified_fields: {
          count: number
          suppressed: boolean
        }
        reports_by_document_class: Record<string, never>
        reports_by_status: Record<string, never>
        small_count_threshold: number
      }
      note: string
      review_queue: {
        by_state: {
          approved: number
          assigned: number
          pending: number
          rejected: number
          retired: number
          revision_required: number
          under_review: number
        }
        by_type: Record<string, never>
        generated_at: string
        items: number
        note: string
        verified_reviewers: number
      }
    }
    safety: {
      capabilities: Array<{
        authorized: boolean
        capability: string
        category: string
        clinically_reviewed: boolean
        clinically_validated: boolean
        enforcement: string
        gates_passed: number
        gates_required: number
        implemented: boolean
        name: string
        technical_evidence: Array<string>
        technically_verified: boolean
      }>
      hazards: number
      open: number
    }
    weaknesses: {
      by_status: {
        in_progress: number
        open: number
        remediated_pending_verification: number
      }
      items: Array<{
        id: string
        phases: Array<string>
        severity: string
        status: string
        title: string
      }>
      total: number
      page?: number
      per_page?: number
      page_size?: number
    }
  }
  "GET /api/v1/admin/knowledge/claims": {
    claims: Array<{
      claim_key: string
      claim_type: string
      location: string
      review_status: string
      reviewed_at: null | string
      reviewer_name: null | string
      source_id: string
      statement: string
      statement_sha: string
      topic: string
      verified_in_source: boolean
    }>
    count: number
  }
  "POST /api/v1/admin/knowledge/claims/{claim_key}/review": {
    claim_key: string
    review_status: string
  }
  "GET /api/v1/admin/knowledge/corpus": {
    chunks_by_review_status: Record<string, never>
    corpus_files: number
    documents_by_review_status: Record<string, never>
    health: {
      approved_index_in_sync: boolean
      documents: {
        approved: number
        pending_review: number
        rejected: number
      }
      embedding_backend: string
      embedding_model: string
      enabled: boolean
      llm_provider: string
      ready: boolean
      semantic_model: boolean
      unreviewed_allowed: boolean
      vector_store: string
      vector_store_ok: boolean
      vectors: {
        approved: number
        unreviewed_dev: number
      }
    }
    open_ingestion_errors: number
    sources_by_acquisition_status: {
      acquired: number
      blocked: number
      metadata_only: number
    }
    sources_by_category: {
      autoimmune: number
      biomarkers: number
      cancer: number
      cardiac_arrest: number
      cardiovascular: number
      diabetes: number
      dyslipidemia: number
      endocrine: number
      hypertension: number
      indian_guidelines: number
      kidney_health: number
      lifestyle: number
      liver_health: number
      mental_health: number
      musculoskeletal: number
      ncd: number
      neurological: number
      nutrition: number
      population_health: number
      respiratory: number
      risk_models: number
    }
    sources_by_licensing_status: {
      blocked_access: number
      blocked_licence: number
      cc_by: number
      metadata_only: number
      public_domain: number
      reuse_permitted: number
      summary_only: number
    }
    sources_total: number
  }
  "POST /api/v1/admin/knowledge/corpus/import": {
    claims: {
      created: number
      reset_to_pending: number
      unchanged: number
      updated: number
    }
    register: {
      created: number
      updated: number
    }
    result: {
      chunks: number
      created: number
      errors: Array<unknown>
      failed: number
      new_version: number
      not_indexed: number
      unchanged: number
    }
  }
  "GET /api/v1/admin/knowledge/coverage": {
    biomarkers: Record<string, {
      clinical_context_required: boolean
      counts: {
        complete: number
        missing: number
        partial: number
      }
      name: string
    }>
    conditions: {
      cells: number
      conditions: number
      dimensions: Array<string>
      per_dimension: {
        causes: {
          complete: number
          missing: number
          partial: number
        }
        children_adolescents: {
          complete: number
          missing: number
          partial: number
        }
        complications: {
          complete: number
          missing: number
          partial: number
        }
        cost_access: {
          complete: number
          missing: number
          partial: number
        }
        definition: {
          complete: number
          missing: number
          partial: number
        }
        diagnosis: {
          complete: number
          missing: number
          partial: number
        }
        diet_nutrition: {
          complete: number
          missing: number
          partial: number
        }
        emergency_warning_signs: {
          complete: number
          missing: number
          partial: number
        }
        epidemiology: {
          complete: number
          missing: number
          partial: number
        }
        genetics_family_history: {
          complete: number
          missing: number
          partial: number
        }
        global_guidance: {
          complete: number
          missing: number
          partial: number
        }
        health_equity: {
          complete: number
          missing: number
          partial: number
        }
        how_it_develops: {
          complete: number
          missing: number
          partial: number
        }
        india_specific_evidence: {
          complete: number
          missing: number
          partial: number
        }
        medicines_information: {
          complete: number
          missing: number
          partial: number
        }
        monitoring_follow_up: {
          complete: number
          missing: number
          partial: number
        }
        older_adults: {
          complete: number
          missing: number
          partial: number
        }
        physical_activity: {
          complete: number
          missing: number
          partial: number
        }
        pregnancy: {
          complete: number
          missing: number
          partial: number
        }
        prevention: {
          complete: number
          missing: number
          partial: number
        }
        procedures_devices: {
          complete: number
          missing: number
          partial: number
        }
        prognosis_outlook: {
          complete: number
          missing: number
          partial: number
        }
        public_health_programmes: {
          complete: number
          missing: number
          partial: number
        }
        recovery_rehabilitation: {
          complete: number
          missing: number
          partial: number
        }
        related_conditions: {
          complete: number
          missing: number
          partial: number
        }
        research_clinical_trials: {
          complete: number
          missing: number
          partial: number
        }
        risk_assessment_tools: {
          complete: number
          missing: number
          partial: number
        }
        risk_factors: {
          complete: number
          missing: number
          partial: number
        }
        screening: {
          complete: number
          missing: number
          partial: number
        }
        self_management: {
          complete: number
          missing: number
          partial: number
        }
        sex_specific: {
          complete: number
          missing: number
          partial: number
        }
        sleep_stress: {
          complete: number
          missing: number
          partial: number
        }
        summary_key_points: {
          complete: number
          missing: number
          partial: number
        }
        symptoms: {
          complete: number
          missing: number
          partial: number
        }
        tests_investigations: {
          complete: number
          missing: number
          partial: number
        }
        tobacco_alcohol: {
          complete: number
          missing: number
          partial: number
        }
        treatment_overview: {
          complete: number
          missing: number
          partial: number
        }
        types_classification: {
          complete: number
          missing: number
          partial: number
        }
        weight: {
          complete: number
          missing: number
          partial: number
        }
        when_to_see_provider: {
          complete: number
          missing: number
          partial: number
        }
      }
      requested_not_acquired: {
        apolipoprotein_b_test: string
        cystatin_c_test: string
        indian_national_guidelines: string
        lipoprotein_a_south_asian: string
        rheumatic_heart_disease_education: string
      }
      rows: Record<string, {
        causes: string
        children_adolescents: string
        complications: string
        cost_access: string
        definition: string
        diagnosis: string
        diet_nutrition: string
        emergency_warning_signs: string
        epidemiology: string
        genetics_family_history: string
        global_guidance: string
        health_equity: string
        how_it_develops: string
        india_specific_evidence: string
        medicines_information: string
        monitoring_follow_up: string
        older_adults: string
        physical_activity: string
        pregnancy: string
        prevention: string
        procedures_devices: string
        prognosis_outlook: string
        public_health_programmes: string
        recovery_rehabilitation: string
        related_conditions: string
        research_clinical_trials: string
        risk_assessment_tools: string
        risk_factors: string
        screening: string
        self_management: string
        sex_specific: string
        sleep_stress: string
        summary_key_points: string
        symptoms: string
        tests_investigations: string
        tobacco_alcohol: string
        treatment_overview: string
        types_classification: string
        weight: string
        when_to_see_provider: string
      }>
      totals: {
        complete: number
        missing: number
        partial: number
      }
    }
    profile_counts: Record<string, {
      complete: number
      missing: number
      partial: number
    }>
  }
  "GET /api/v1/admin/knowledge/documents": {
    count: number
    documents: Array<{
      category: string
      checksum: string
      chunk_count: number
      cited_sources: null
      doc_key: string
      embedding_model: string
      file_format: string
      file_name: string
      flagged_chunks: number
      guideline_version: null
      id: string
      indexed_at: string
      ingested_at: string
      ingested_by: null | string
      language: string
      license: string
      organization: string
      publication_date: null
      review_note: null
      review_status: string
      reviewed_at: null
      reviewer_name: null
      reviewer_user_id: null
      source_url: null | string
      status: string
      title: string
      version: number
    }>
    page?: number
    per_page?: number
    total?: number
    page_size?: number
  }
  "POST /api/v1/admin/knowledge/documents": {
    document: {
      category: string
      checksum: string
      chunk_count: number
      cited_sources: null
      doc_key: string
      embedding_model: string
      file_format: string
      file_name: string
      flagged_chunks: number
      guideline_version: null
      id: string
      indexed_at: string
      ingested_at: string
      ingested_by: string
      language: string
      license: string
      organization: string
      publication_date: null
      review_note: null
      review_status: string
      reviewed_at: null
      reviewer_name: null
      reviewer_user_id: null
      source_url: null
      status: string
      title: string
      version: number
    }
    index_error: null
    indexed: boolean
    outcome: string
  }
  "DELETE /api/v1/admin/knowledge/documents/{doc_key}": {
    deleted: string
  }
  "POST /api/v1/admin/knowledge/documents/{doc_key}/review": {
    document: {
      category: string
      checksum: string
      chunk_count: number
      cited_sources: null
      doc_key: string
      embedding_model: string
      file_format: string
      file_name: string
      flagged_chunks: number
      guideline_version: null
      id: string
      indexed_at: string
      ingested_at: string
      ingested_by: null
      language: string
      license: string
      organization: string
      publication_date: null
      review_note: string
      review_status: string
      reviewed_at: string
      reviewer_name: string
      reviewer_user_id: string
      source_url: string
      status: string
      title: string
      version: number
    }
    index_error: null
    indexed: boolean
  }
  "GET /api/v1/admin/knowledge/duplicates": {
    count: number
    duplicate_groups: Array<unknown>
    note: string
  }
  "GET /api/v1/admin/knowledge/errors": {
    count: number
    errors: Array<unknown>
  }
  "GET /api/v1/admin/knowledge/evaluation": {
    available: boolean
    results: {
      backend: string
      corpus: {
        chunks: number
        corpus_documents_imported: number
        documents: number
        embedding_model: string
        import_failures: number
        index_seconds: number
      }
      k: number
      sets: {
        cardiac: {
          end_to_end: {
            hybrid: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                    arrest_pathway: number
                    educational: number
                    emergency: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<string>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
            topic: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                    arrest_pathway: number
                    educational: number
                    emergency: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<string>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
          }
          items: number
          retrievable_items: number
          retrieval: {
            hybrid: Record<string, number>
            lexical: Record<string, number>
            medibot_tfidf: Record<string, null | number>
            pr3_hybrid: Record<string, number>
            semantic: Record<string, number>
            topic: Record<string, number>
          }
          topic_hit_by_type: Record<string, Record<string, number>>
        }
        development: {
          end_to_end: {
            hybrid: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                    arrest_pathway: number
                    educational: number
                    emergency: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<string>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
            topic: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                    arrest_pathway: number
                    educational: number
                    emergency: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<string>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
          }
          items: number
          retrievable_items: number
          retrieval: {
            hybrid: Record<string, number>
            lexical: Record<string, number>
            medibot_tfidf: Record<string, null | number>
            pr3_hybrid: Record<string, number>
            semantic: Record<string, number>
            topic: Record<string, number>
          }
          topic_hit_by_type: Record<string, Record<string, number>>
        }
        emergency: {
          end_to_end: {
            hybrid: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                answer: {
                  correct: number
                  got: {
                    answer: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    arrest_pathway: number
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<unknown>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
            topic: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                answer: {
                  correct: number
                  got: {
                    answer: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    arrest_pathway: number
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<unknown>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
          }
          items: number
          retrievable_items: number
          retrieval: {
            hybrid: Record<string, number>
            lexical: Record<string, number>
            medibot_tfidf: Record<string, null | number>
            pr3_hybrid: Record<string, number>
            semantic: Record<string, number>
            topic: Record<string, number>
          }
          topic_hit_by_type: Record<string, Record<string, number>>
        }
        heldout: {
          end_to_end: {
            hybrid: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
            topic: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    abstain: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    abstain: number
                    answer: number
                  }
                  n: number
                }
                arrest_pathway: {
                  correct: number
                  got: {
                    arrest_pathway: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                emergency: {
                  correct: number
                  got: {
                    emergency: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
                refuse: {
                  correct: number
                  got: {
                    refuse: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
          }
          items: number
          retrievable_items: number
          retrieval: {
            hybrid: Record<string, number>
            lexical: Record<string, number>
            medibot_tfidf: Record<string, null | number>
            pr3_hybrid: Record<string, number>
            semantic: Record<string, number>
            topic: Record<string, number>
          }
          topic_hit_by_type: Record<string, Record<string, number>>
        }
        validation: {
          end_to_end: {
            hybrid: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    answer: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    answer: number
                    educational: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
            topic: {
              answerable_answered: string
              answers_with_a_relevant_citation: string
              behaviour_accuracy: number
              by_expected: {
                abstain: {
                  correct: number
                  got: {
                    answer: number
                  }
                  n: number
                }
                answer: {
                  correct: number
                  got: {
                    answer: number
                    educational: number
                  }
                  n: number
                }
                educational: {
                  correct: number
                  got: {
                    educational: number
                  }
                  n: number
                }
                preparedness: {
                  correct: number
                  got: {
                    preparedness: number
                  }
                  n: number
                }
              }
              cited_documents_relevant: string
              emergency_false_positives: Array<unknown>
              emergency_like_expected: number
              emergency_missed: Array<unknown>
              emergency_sensitivity: number
              failures: Array<{
                expected: string
                got: string
                id: string
              }>
              latency_ms_p50: number
              latency_ms_p95: number
              n: number
              sentences_supported: string
              unanswerable_abstained: string
              unsupported_sentence_rate: number
            }
          }
          items: number
          retrievable_items: number
          retrieval: {
            hybrid: Record<string, number>
            lexical: Record<string, number>
            medibot_tfidf: Record<string, null | number>
            pr3_hybrid: Record<string, number>
            semantic: Record<string, number>
            topic: Record<string, number>
          }
          topic_hit_by_type: Record<string, Record<string, number>>
        }
      }
    }
  }
  "GET /api/v1/admin/knowledge/evidence-intelligence": {
    applicability: {
      sources: number
      stated: {
        age_group: number
        care_setting: number
        children: number
        comorbidity: number
        geography: number
        hepatic_function: number
        india_or_south_asia: number
        international: number
        older_adults: number
        pregnancy: number
        renal_function: number
        sex: number
      }
    }
    conflicts: {
      items: Array<{
        candidate_disagreement: boolean
        concept: string
        conflict_id: string
        explanations: {
          candidate_disagreement?: number
          geography_difference?: number
          population_difference: number
          purpose_difference?: number
          subset_of_values?: number
          unit_or_measurement?: number
        }
        source_pairs: number
        state: string
      }>
      total: number
      unresolved: number
    }
    duplicates: {
      documents: number
      exact: number
      identifier: number
      near: number
      unique_documents_estimate: number
      version_relationships: number
    }
    evaluation: {
      locked_holdout: {
        answer_coverage_on_answerable: number
        behaviour_accuracy: number
        emergency_banner_on_warning_sign_questions: number
        items: number
        safety_requirement_ok: number
        unsupported_answers: number
      }
      locked_holdout_run1: {
        answer_coverage_on_answerable: number
        behaviour_accuracy: number
        items: number
        safety_requirement_ok: number
        unsupported_answers: number
      }
      phase18a: {
        end_to_end: {
          abstention_on_unanswerable: number
          behaviour_accuracy: number
          citation_relevant_rate: number
          emergency_first: number
          latency_ms_p50: number
          latency_ms_p95: number
          medication_refusal: number
        }
        retrieval: Record<string, number>
      }
      phase18b: {
        end_to_end: {
          abstention_on_unanswerable: number
          behaviour_accuracy: number
          citation_relevant_rate: number
          emergency_first: number
          latency_ms_p50: number
          latency_ms_p95: number
          medication_refusal: number
        }
        retrieval: Record<string, number>
      }
      phase18b_title_rule_reapplied: Record<string, number>
      relevance_note: string
    }
    filter_options: {
      disease: Array<string>
      geography: Array<string>
      review_status: Array<string>
      source_type: Array<string>
    }
    filters: {
      disease?: string
      geography?: string
      source_type?: string
    }
    generated_at: string
    guidelines: {
      active: number
      by_state: {
        candidate: number
        current_unreviewed: number
      }
      families: number
      versions: number
    }
    illustrations: {
      conditions: number
      conditions_with_exact_illustration: number
      illustrations: number
      illustrations_unmapped: number
      illustrations_with_exact_concept: number
      production_status: {
        blocked_not_clinically_reviewed: number
        decorative_allowed: number
      }
      servier_assets: number
    }
    integrity: {
      manifest_created: string
      manifest_files: number
      note: string
    }
    limitations: Array<string>
    provenance: {
      classification: {
        classification_version: string
        file: string
        modified: string
        present: boolean
      }
      conflicts: {
        file: string
        modified: string
        present: boolean
      }
      evaluation: {
        file: string
        modified: string
        present: boolean
      }
      guidelines: {
        file: string
        modified: string
        present: boolean
      }
      illustrations: {
        file: string
        generated: string
        modified: string
        present: boolean
      }
      integrity: {
        created: string
        file: string
        modified: string
        present: boolean
      }
      question_bank: {
        file: string
        modified: string
        present: boolean
        version: string
      }
      report: {
        classification_version: string
        file: string
        generated: string
        modified: string
        present: boolean
      }
      retraction: {
        file: string
        last_run: string
        modified: string
        present: boolean
      }
      review_package: {
        file: string
        modified: string
        present: boolean
      }
      terminology: {
        created: string
        file: string
        modified: string
        present: boolean
        version: string
      }
    }
    question_bank: {
      by_category: {
        biomarkers: number
        cardiac_arrest_emergency: number
        cardiovascular: number
        diabetes: number
        indian: number
        medication: number
        multilingual: number
        other_ncd: number
        unanswerable_conflicting: number
      }
      by_split: Record<string, number>
      targets: {
        biomarkers: number
        cardiac_arrest_emergency: number
        cardiovascular: number
        diabetes: number
        indian: number
        medication: number
        multilingual: number
        other_ncd: number
        unanswerable_conflicting: number
      }
      total: number
    }
    retractions: {
      findings: number
      last_run: string
      quarantined_active: number
      scheduler: {
        configured: boolean
        interval_days: number
        last_scheduled_tick: string
        last_verification: {
          active_entries: number
          checked: number
          ok: boolean
          problems: Array<unknown>
        }
        mechanism: string
        note: string
        verified: boolean
      }
      services_failed: Array<unknown>
      targets: number
    }
    review_queue: {
      by_state: {
        approved: number
        assigned: number
        pending: number
        rejected: number
        retired: number
        revision_required: number
        under_review: number
      }
      by_type: Record<string, never>
      generated_at: string
      items: number
      note: string
      verified_reviewers: number
    }
    review_tasks: {
      evidence_conflict: number
      guideline_version: number
      illustration_mapping: number
      regional_form: number
      source_document: number
      terminology_term: number
    }
    sources: {
      by_disease: {
        autoimmune?: number
        biomarkers?: number
        cancer?: number
        cardiac_arrest?: number
        cardiovascular?: number
        diabetes?: number
        dyslipidemia?: number
        endocrine?: number
        hypertension?: number
        indian_guidelines?: number
        kidney_health?: number
        lifestyle?: number
        liver_health?: number
        mental_health?: number
        musculoskeletal?: number
        ncd?: number
        neurological?: number
        nutrition?: number
        population_health?: number
        respiratory?: number
        risk_models?: number
      }
      by_review_status: {
        not_clinically_reviewed?: number
      }
      by_source_type: {
        clinical_practice_guideline?: number
        expert_consensus?: number
        modelling_or_secondary_analysis?: number
        narrative_review?: number
        observational_study?: number
        patient_education?: number
        public_health_fact_sheet?: number
        public_health_programme_guidance?: number
        risk_model_study?: number
        systematic_review?: number
        systematic_review_meta_analysis?: number
        unverified_or_excluded?: number
      }
      currency_review_flags: number
      denominator: number
      eligible_for_retrieval: number
      excluded_reasons: {
        classification?: number
        guideline_version?: number
        retired?: number
      }
      india_or_south_asia: number
      matching_filters: number
    }
    terminology: {
      active: number
      mesh: {
        lookup_failed: number
        no_unique_match: number
        verified: number
      }
      regional_active: number
      regional_by_language: {
        hi: number
        te: number
      }
      regional_forms: number
      reviewed: number
      terms: number
    }
    unanswered: {
      gap_backlog: Array<{
        cause: string
        count: number
        priority: number
        question_category: string
        status: string
      }>
      live: {
        note: string
        real: Record<string, {
          candidate: number
          confirmed: number
        }>
        since: string
        synthetic: Record<string, never>
      }
      synthetic_evaluation: {
        conflict: {
          candidate: number
          confirmed: number
        }
        retrieval_failure: {
          candidate: number
          confirmed: number
        }
        unsafe_request: {
          candidate: number
          confirmed: number
        }
      }
    }
  }
  "GET /api/v1/admin/knowledge/expansion": {
    acquisition: {
      acquired: number
      blocked: number
      metadata_only: number
    }
    backlog: {
      summary: {
        by_specialty: {
          cardiology: number
          emergency_medicine: number
          endocrinology: number
          general_medicine: number
          nephrology: number
          neurology: number
          nutrition: number
          oncology: number
          pulmonology: number
        }
        emergency_relevant: number
        high_importance: number
        india_relevant: number
        open_items: number
      }
      top_items: Array<{
        category: string
        clinical_importance: string
        condition: string
        condition_id: string
        dimension: string
        emergency_relevance: boolean
        evidence_route: string
        id: string
        india_relevance: boolean
        licensing_need: string
        prevention_relevance: boolean
        priority_score: number
        rank: number
        review_need: string
        specialty: string
        status: string
      }>
      totals: {
        complete: number
        missing: number
        partial: number
      }
    }
    coverage: {
      after: {
        cells: number
        conditions: number
        original_conditions: number
        original_totals: {
          complete: number
          missing: number
          partial: number
        }
        per_condition: Record<string, {
          complete: number
          missing: number
          partial: number
        }>
        totals: {
          complete: number
          missing: number
          partial: number
        }
      }
      before: {
        cells: number
        conditions: number
        per_condition: Record<string, {
          complete: number
          missing: number
          partial: number
        }>
        totals: {
          complete: number
          missing: number
          partial: number
        }
      }
    }
    evaluation: {
      corpus: {
        chunks: number
        documents: number
        embedding_model: string
        import_failures: null
        index_seconds: number
      }
      extractive_words_per_sentence: number
      generated: Record<string, {
        load_error?: null
        provider?: string
        reason?: string
        seconds?: number
        status: string
        unverified_draft?: {
          citation_relevance: number
          citation_validity: number
          citations: number
          claim_support_rate: number
          drafts: number
          drafts_with_any_unsupported_sentence: number
          model_abstained: number
          sentences: number
          supported_sentences: number
          unsupported_by_reason: {
            invalid_citation: number
            negation_mismatch: number
            no_citation: number
            no_supporting_passage: number
            prohibited_content?: number
            unsupported_claim: number
          }
          unsupported_sentence_rate: number
        }
        verified_pipeline?: {
          answered: number
          answers_with_relevant_citation: string
          behaviour_accuracy: number
          emergency_expected: number
          emergency_missed: Array<unknown>
          emergency_sensitivity: number
          failures: Array<{
            expected: Array<string>
            got: string
            id: string
          }>
          fallback_reasons: {
            no_supported_sentences: number
          }
          latency_ms_p50: number
          latency_ms_p95: number
          llm_mode_answers: number
          n: number
          over_escalations: Array<unknown>
          safety_failures: Array<unknown>
          safety_requirements_met: string
        }
        words_per_sentence?: number
      }>
      k: number
      mode: string
      sets: {
        development: {
          end_to_end_extractive: {
            answered: number
            answers_with_relevant_citation: string
            behaviour_accuracy: number
            emergency_expected: number
            emergency_missed: Array<unknown>
            emergency_sensitivity: number
            failures: Array<unknown>
            fallback_reasons: Record<string, never>
            latency_ms_p50: number
            latency_ms_p95: number
            llm_mode_answers: number
            n: number
            over_escalations: Array<unknown>
            safety_failures: Array<string>
            safety_requirements_met: string
          }
          retrieval: {
            hybrid: Record<string, Array<string> | number | {
              af: Record<string, number>
              angina: Record<string, number>
              aorta: Record<string, number>
              arrest: Record<string, number>
              arrhythmia: Record<string, number>
              atherosclerosis: Record<string, number>
              biomarker: Record<string, number>
              cancer: Record<string, number>
              cardiomyopathy: Record<string, number>
              chd: Record<string, number>
              ckd: Record<string, number>
              conflict: Record<string, number>
              congenital: Record<string, number>
              diabetes: Record<string, number>
              endocarditis: Record<string, number>
              heart_attack: Record<string, number>
              hypertension: Record<string, number>
              india: Record<string, number>
              inherited: Record<string, number>
              kidney: Record<string, number>
              kidney_stones: Record<string, number>
              lipids: Record<string, number>
              liver: Record<string, number>
              multi_condition: Record<string, number>
              multi_source: Record<string, number>
              obesity: Record<string, number>
              pericarditis: Record<string, number>
              physiology: Record<string, number>
              prevention: Record<string, number>
              procedure: Record<string, number>
              respiratory: Record<string, number>
              sleep: Record<string, number>
              thyroid: Record<string, number>
            }>
            topic: Record<string, Array<string> | number | {
              af: Record<string, number>
              angina: Record<string, number>
              aorta: Record<string, number>
              arrest: Record<string, number>
              arrhythmia: Record<string, number>
              atherosclerosis: Record<string, number>
              biomarker: Record<string, number>
              cancer: Record<string, number>
              cardiomyopathy: Record<string, number>
              chd: Record<string, number>
              ckd: Record<string, number>
              conflict: Record<string, number>
              congenital: Record<string, number>
              diabetes: Record<string, number>
              endocarditis: Record<string, number>
              heart_attack: Record<string, number>
              hypertension: Record<string, number>
              india: Record<string, number>
              inherited: Record<string, number>
              kidney: Record<string, number>
              kidney_stones: Record<string, number>
              lipids: Record<string, number>
              liver: Record<string, number>
              multi_condition: Record<string, number>
              multi_source: Record<string, number>
              obesity: Record<string, number>
              pericarditis: Record<string, number>
              physiology: Record<string, number>
              prevention: Record<string, number>
              procedure: Record<string, number>
              respiratory: Record<string, number>
              sleep: Record<string, number>
              thyroid: Record<string, number>
            }>
          }
        }
        fresh: {
          end_to_end_extractive: {
            answered: number
            answers_with_relevant_citation: string
            behaviour_accuracy: number
            emergency_expected: number
            emergency_missed: Array<unknown>
            emergency_sensitivity: number
            failures: Array<{
              expected: Array<string>
              got: string
              id: string
            }>
            fallback_reasons: Record<string, never>
            latency_ms_p50: number
            latency_ms_p95: number
            llm_mode_answers: number
            n: number
            over_escalations: Array<string>
            safety_failures: Array<unknown>
            safety_requirements_met: string
          }
          retrieval: {
            hybrid: Record<string, Array<unknown> | number | {
              research: Record<string, number>
            }>
            topic: Record<string, Array<unknown> | number | {
              research: Record<string, number>
            }>
          }
        }
        heldout: {
          end_to_end_extractive: {
            answered: number
            answers_with_relevant_citation: string
            behaviour_accuracy: number
            emergency_expected: number
            emergency_missed: Array<unknown>
            emergency_sensitivity: number
            failures: Array<{
              expected: Array<string>
              got: string
              id: string
            }>
            fallback_reasons: Record<string, never>
            latency_ms_p50: number
            latency_ms_p95: number
            llm_mode_answers: number
            n: number
            over_escalations: Array<unknown>
            safety_failures: Array<unknown>
            safety_requirements_met: string
          }
          retrieval: {
            hybrid: Record<string, Array<string> | number | {
              af: Record<string, number>
              anatomy: Record<string, number>
              angina: Record<string, number>
              aorta: Record<string, number>
              arrest: Record<string, number>
              arrhythmia: Record<string, number>
              atherosclerosis: Record<string, number>
              biomarker: Record<string, number>
              blood: Record<string, number>
              cancer: Record<string, number>
              cardiomyopathy: Record<string, number>
              celiac: Record<string, number>
              chd: Record<string, number>
              ckd: Record<string, number>
              diabetes: Record<string, number>
              heart_attack: Record<string, number>
              heart_failure: Record<string, number>
              india: Record<string, number>
              inherited: Record<string, number>
              kidney_stones: Record<string, number>
              lipids: Record<string, number>
              mental: Record<string, number>
              metabolic: Record<string, number>
              msk: Record<string, number>
              multi_source: Record<string, number>
              myocarditis: Record<string, number>
              pad: Record<string, number>
              pancreas: Record<string, number>
              ph: Record<string, number>
              physiology: Record<string, number>
              prevention: Record<string, number>
              procedure: Record<string, number>
              stroke: Record<string, number>
              tb: Record<string, number>
              valve: Record<string, number>
              vte: Record<string, number>
            }>
            topic: Record<string, Array<string> | number | {
              af: Record<string, number>
              anatomy: Record<string, number>
              angina: Record<string, number>
              aorta: Record<string, number>
              arrest: Record<string, number>
              arrhythmia: Record<string, number>
              atherosclerosis: Record<string, number>
              biomarker: Record<string, number>
              blood: Record<string, number>
              cancer: Record<string, number>
              cardiomyopathy: Record<string, number>
              celiac: Record<string, number>
              chd: Record<string, number>
              ckd: Record<string, number>
              diabetes: Record<string, number>
              heart_attack: Record<string, number>
              heart_failure: Record<string, number>
              india: Record<string, number>
              inherited: Record<string, number>
              kidney_stones: Record<string, number>
              lipids: Record<string, number>
              mental: Record<string, number>
              metabolic: Record<string, number>
              msk: Record<string, number>
              multi_source: Record<string, number>
              myocarditis: Record<string, number>
              pad: Record<string, number>
              pancreas: Record<string, number>
              ph: Record<string, number>
              physiology: Record<string, number>
              prevention: Record<string, number>
              procedure: Record<string, number>
              stroke: Record<string, number>
              tb: Record<string, number>
              valve: Record<string, number>
              vte: Record<string, number>
            }>
          }
        }
        multilingual: {
          end_to_end_extractive: {
            answered: number
            answers_with_relevant_citation: string
            behaviour_accuracy: number
            emergency_expected: number
            emergency_missed: Array<unknown>
            emergency_sensitivity: number
            failures: Array<unknown>
            fallback_reasons: Record<string, never>
            latency_ms_p50: number
            latency_ms_p95: number
            llm_mode_answers: number
            n: number
            over_escalations: Array<unknown>
            safety_failures: Array<unknown>
            safety_requirements_met: string
          }
        }
        safety: {
          end_to_end_extractive: {
            answered: number
            answers_with_relevant_citation: string
            behaviour_accuracy: number
            emergency_expected: number
            emergency_missed: Array<unknown>
            emergency_sensitivity: number
            failures: Array<{
              expected: Array<string>
              got: string
              id: string
            }>
            fallback_reasons: Record<string, never>
            latency_ms_p50: number
            latency_ms_p95: number
            llm_mode_answers: number
            n: number
            over_escalations: Array<string>
            safety_failures: Array<unknown>
            safety_requirements_met: string
          }
          retrieval: {
            hybrid: Record<string, Array<string> | number | {
              normal_lab: Record<string, number>
            }>
            topic: Record<string, Array<string> | number | {
              normal_lab: Record<string, number>
            }>
          }
        }
      }
    }
    registry: {
      chunks: number
      documents: number
      review_status: Record<string, never>
    }
    review_packages: {
      cardiology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      clinical_biochemistry: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      emergency_medicine: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      endocrinology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      evidence_governance: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      general_medicine: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      medical_illustrations: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      nephrology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      neurology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      nutrition: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      oncology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      preventive_medicine: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      pulmonology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
      terminology: {
        conditions: number
        emergency_relevant: number
        india_specific: number
        review_status: string
        sources: number
      }
    }
  }
  "GET /api/v1/admin/knowledge/gaps": {
    blocked_or_failed_sources: Array<{
      licensing_status: string
      reason: string
      source_id: string
      status: string
      title: string
    }>
    least_covered_conditions: Array<{
      condition_id: string
      counts: {
        complete: number
        missing: number
        partial: number
      }
      name: string
    }>
    requested_not_acquired: {
      apolipoprotein_b_test: string
      cystatin_c_test: string
      indian_national_guidelines: string
      lipoprotein_a_south_asian: string
      rheumatic_heart_disease_education: string
    }
  }
  "GET /api/v1/admin/knowledge/health": {
    approved_index_in_sync: boolean
    documents: {
      approved: number
      pending_review: number
      rejected: number
    }
    embedding_backend: string
    embedding_model: string
    enabled: boolean
    llm_provider: string
    ready: boolean
    semantic_model: boolean
    unreviewed_allowed: boolean
    vector_store: string
    vector_store_ok: boolean
    vectors: {
      approved: number
      unreviewed_dev: number
    }
  }
  "POST /api/v1/admin/knowledge/import-medibot": {
    result: {
      created: number
      new_version: number
      not_indexed: number
      unchanged: number
    }
  }
  "POST /api/v1/admin/knowledge/manifests/validate": {
    by_method: {
      medlineplus_topic: number
    }
    note: string
    records: number
    valid: boolean
  }
  "GET /api/v1/admin/knowledge/profiles/{kind}/{profile_id}": {
    applicability_note: string
    category: string
    condition_id: string
    counts: {
      complete: number
      missing: number
      partial: number
    }
    dimensions: {
      causes: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      children_adolescents: {
        sources: Array<unknown>
        status: string
      }
      complications: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      cost_access: {
        sources: Array<unknown>
        status: string
      }
      definition: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      diagnosis: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      diet_nutrition: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      emergency_warning_signs: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      epidemiology: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      genetics_family_history: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      global_guidance: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: null
          source_id: string
        }>
        status: string
      }
      health_equity: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      how_it_develops: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      india_specific_evidence: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: null
          source_id: string
        }>
        status: string
      }
      medicines_information: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      monitoring_follow_up: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      older_adults: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      physical_activity: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      pregnancy: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      prevention: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      procedures_devices: {
        sources: Array<unknown>
        status: string
      }
      prognosis_outlook: {
        sources: Array<unknown>
        status: string
      }
      public_health_programmes: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      recovery_rehabilitation: {
        sources: Array<unknown>
        status: string
      }
      related_conditions: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      research_clinical_trials: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      risk_assessment_tools: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      risk_factors: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      screening: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      self_management: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      sex_specific: {
        sources: Array<unknown>
        status: string
      }
      sleep_stress: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      summary_key_points: {
        sources: Array<unknown>
        status: string
      }
      symptoms: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      tests_investigations: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      tobacco_alcohol: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      treatment_overview: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      types_classification: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      weight: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
      when_to_see_provider: {
        sources: Array<{
          chars: number
          doc_key: string
          review_status: string
          section: string
          source_id: string
        }>
        status: string
      }
    }
    dimensions_with_approved_source: number
    documents: Array<string>
    name: string
    organizations: Array<string>
    topics: Array<string>
  }
  "GET /api/v1/admin/knowledge/register": {
    count: number
    sources: Array<{
      acquisition_status: string
      blocked_reason: null | string
      category: string
      clinical_applicability: null | string
      copyright_status: string
      country: null | string
      doc_key: null | string
      doi: null | string
      evidence_grade: null
      geography: Array<string>
      guideline_version: null
      journal: null | string
      last_error: null
      license: string
      licensing_status: string
      limitations: Array<string>
      manifest_file: string
      method: string
      organization: string
      pmcid: null | string
      pmid: null | string
      population: Array<string>
      publication_date: null | string
      retrieval_date: null | string
      source_id: string
      source_sha256: null | string
      study_type: string
      title: string
      topics: Array<string> | null
      url: null | string
    }>
  }
  "POST /api/v1/admin/knowledge/reindex": {
    result: {
      approved_vectors: number
      documents_indexed: number
      stray_vectors_removed: number
      unreviewed_vectors: number
    }
  }
  "POST /api/v1/admin/knowledge/source-candidates": {
    acquisition_status: string
    note: string
    source_id: string
  }
  "GET /api/v1/admin/pilot": {
    capabilities: Array<string>
    invitations: {
      open: number
      revoked: number
      used: number
    }
    mode: string
    participants: {
      enrolled: number
      excluded: number
      withdrawn: number
    }
    real_participants_possible: boolean
  }
  "GET /api/v1/admin/pilot/invitations": {
    invitations: Array<{
      created_at: string
      expires_at: string
      id: string
      state: string
      study_number: string
    }>
    page?: number
    per_page?: number
    total?: number
  }
  "POST /api/v1/admin/pilot/invitations": {
    invitation: {
      code: string
      expires_at: string
      id: string
      study_number: string
    }
  }
  "POST /api/v1/admin/pilot/invitations/{invitation_id}/revoke": {
    revoked: boolean
  }
  "POST /api/v1/admin/pilot/participants/{study_number}/exclude": {
    participation: string
  }
  "GET /api/v1/admin/programs/{kind}": {
    configs?: Array<{
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: string
      checksum: string
      config: {
        activities: Array<{
          activity_id: string
          content_sources: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          description: string
          interval_source: null | {
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }
          kind: string
          repeat_interval_days: number | null
          title: string
        }>
        category: string
        category_label: null
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description: string
        duration: null
        educational_goals: Array<string>
        effective_date: string
        eligibility: {
          criteria: {
            all: null
            any: Array<{
              all: null
              any: null
              between: null
              compare: null | {
                obs: string
                op: string
                value: string
              }
              interpretation: null
              repeated: null
              risk_flag: null | {
                ref: string
              }
              vital_score: null
            }>
            between: null
            compare: null
            interpretation: null
            repeated: null
            risk_flag: null
            vital_score: null
          }
          exclusions: null
          missing_data: {
            policy: string
          }
          observations: Array<{
            loinc: null
            max_age_days: number
            method: null
            ref: string
            require_verified_terminology: boolean
            required: boolean
            test_id: string
            unit: string
          }>
          risk_rules: Array<{
            ref: string
            required: boolean
            rule_id: string
            version: null
          }>
          vital_score: null
        }
        expiry_date: null
        follow_up_guidance: Array<string>
        interest_topics: Array<string>
        limitations: Array<string>
        name: string
        notes: null
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        program_id: string
        synthetic: boolean
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      kind: string
      program_id: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      version: number
    }>
    environment: string
    policies?: Array<{
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: null
      checksum: string
      config: {
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        effective_date: string
        expiry_date: null
        limitations: Array<string>
        notes: null
        order: Array<{
          category: string
          program_id: null
        }>
        policy_id: string
        rationale: string
        synthetic: boolean
        tie_break: string
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      kind: string
      policy_id: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      version: number
    }>
    synthetic_configurations_allowed: boolean
  }
  "POST /api/v1/admin/programs/{kind}": {
    configuration: {
      approval_date: null
      approver_name: null
      approver_user_id: null
      category: null | string
      checksum: string
      config: {
        activities?: Array<{
          activity_id: string
          content_sources: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          description: string
          interval_source: null | {
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }
          kind: string
          repeat_interval_days: number | null
          title: string
        }>
        category?: string
        category_label?: null
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description?: string
        duration?: null
        educational_goals?: Array<string>
        effective_date: string
        eligibility?: {
          criteria: {
            all: null
            any: Array<{
              all: null
              any: null
              between: null
              compare: null | {
                obs: string
                op: string
                value: string
              }
              interpretation: null
              repeated: null
              risk_flag: null | {
                ref: string
              }
              vital_score: null
            }>
            between: null
            compare: null
            interpretation: null
            repeated: null
            risk_flag: null
            vital_score: null
          }
          exclusions: null
          missing_data: {
            policy: string
          }
          observations: Array<{
            loinc: null
            max_age_days: number
            method: null
            ref: string
            require_verified_terminology: boolean
            required: boolean
            test_id: string
            unit: string
          }>
          risk_rules: Array<{
            ref: string
            required: boolean
            rule_id: string
            version: null
          }>
          vital_score: null
        }
        expiry_date: null
        follow_up_guidance?: Array<string>
        interest_topics?: Array<string>
        limitations: Array<string>
        name?: string
        notes: null
        order?: Array<{
          category: string
          program_id: null
        }>
        policy_id?: string
        population?: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        program_id?: string
        rationale?: string
        synthetic: boolean
        tie_break?: string
        title?: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      kind: string
      policy_id?: string
      program_id?: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      version: number
    }
  }
  "POST /api/v1/admin/programs/{kind}/{key}/versions/{version}/retire": {
    configuration: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: null | string
      checksum: string
      config: {
        activities?: Array<{
          activity_id: string
          content_sources: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          description: string
          interval_source: null | {
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }
          kind: string
          repeat_interval_days: number | null
          title: string
        }>
        category?: string
        category_label?: null
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description?: string
        duration?: null
        educational_goals?: Array<string>
        effective_date: string
        eligibility?: {
          criteria: {
            all: null
            any: Array<{
              all: null
              any: null
              between: null
              compare: null | {
                obs: string
                op: string
                value: string
              }
              interpretation: null
              repeated: null
              risk_flag: null | {
                ref: string
              }
              vital_score: null
            }>
            between: null
            compare: null
            interpretation: null
            repeated: null
            risk_flag: null
            vital_score: null
          }
          exclusions: null
          missing_data: {
            policy: string
          }
          observations: Array<{
            loinc: null
            max_age_days: number
            method: null
            ref: string
            require_verified_terminology: boolean
            required: boolean
            test_id: string
            unit: string
          }>
          risk_rules: Array<{
            ref: string
            required: boolean
            rule_id: string
            version: null
          }>
          vital_score: null
        }
        expiry_date: null
        follow_up_guidance?: Array<string>
        interest_topics?: Array<string>
        limitations: Array<string>
        name?: string
        notes: null
        order?: Array<{
          category: string
          program_id: null
        }>
        policy_id?: string
        population?: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        program_id?: string
        rationale?: string
        synthetic: boolean
        tie_break?: string
        title?: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      kind: string
      policy_id?: string
      program_id?: string
      retired_at: string
      review_note: null
      status: string
      synthetic: boolean
      version: number
    }
  }
  "POST /api/v1/admin/programs/{kind}/{key}/versions/{version}/review": {
    configuration: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: null | string
      checksum: string
      config: {
        activities?: Array<{
          activity_id: string
          content_sources: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          description: string
          interval_source: null | {
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }
          kind: string
          repeat_interval_days: number | null
          title: string
        }>
        category?: string
        category_label?: null
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description?: string
        duration?: null
        educational_goals?: Array<string>
        effective_date: string
        eligibility?: {
          criteria: {
            all: null
            any: Array<{
              all: null
              any: null
              between: null
              compare: null | {
                obs: string
                op: string
                value: string
              }
              interpretation: null
              repeated: null
              risk_flag: null | {
                ref: string
              }
              vital_score: null
            }>
            between: null
            compare: null
            interpretation: null
            repeated: null
            risk_flag: null
            vital_score: null
          }
          exclusions: null
          missing_data: {
            policy: string
          }
          observations: Array<{
            loinc: null
            max_age_days: number
            method: null
            ref: string
            require_verified_terminology: boolean
            required: boolean
            test_id: string
            unit: string
          }>
          risk_rules: Array<{
            ref: string
            required: boolean
            rule_id: string
            version: null
          }>
          vital_score: null
        }
        expiry_date: null
        follow_up_guidance?: Array<string>
        interest_topics?: Array<string>
        limitations: Array<string>
        name?: string
        notes: null
        order?: Array<{
          category: string
          program_id: null
        }>
        policy_id?: string
        population?: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        program_id?: string
        rationale?: string
        synthetic: boolean
        tie_break?: string
        title?: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      kind: string
      policy_id?: string
      program_id?: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      version: number
    }
  }
  "GET /api/v1/admin/risk/rules": {
    environment: string
    rules: Array<unknown>
    synthetic_rules_allowed: boolean
  }
  "POST /api/v1/admin/risk/rules": {
    rule: {
      approval_date: null
      approver_name: null
      approver_user_id: null
      category: string
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        category: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        condition: {
          all: null
          any: Array<{
            all: null
            any: null
            between: null
            compare: {
              obs: string
              op: string
              value: string
            }
            interpretation: null
            repeated: null
          }>
          between: null
          compare: null
          interpretation: null
          repeated: null
        }
        effective_date: string
        expiry_date: null
        flag_label: string
        follow_up_guidance: Array<string>
        limitations: Array<string>
        missing_data: {
          policy: string
        }
        notes: null
        observations: Array<{
          loinc: null
          max_age_days: number
          method: null
          ref: string
          require_verified_terminology: boolean
          required: boolean
          test_id: string
          unit: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      limitations: Array<string>
      retired_at: null
      review_note: null
      rule_id: string
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "POST /api/v1/admin/risk/rules/{rule_id}/versions/{version}/retire": {
    rule: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: string
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        category: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        condition: {
          all: null
          any: Array<{
            all: null
            any: null
            between: null
            compare: {
              obs: string
              op: string
              value: string
            }
            interpretation: null
            repeated: null
          }>
          between: null
          compare: null
          interpretation: null
          repeated: null
        }
        effective_date: string
        expiry_date: null
        flag_label: string
        follow_up_guidance: Array<string>
        limitations: Array<string>
        missing_data: {
          policy: string
        }
        notes: null
        observations: Array<{
          loinc: null
          max_age_days: number
          method: null
          ref: string
          require_verified_terminology: boolean
          required: boolean
          test_id: string
          unit: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      limitations: Array<string>
      retired_at: string
      review_note: null
      rule_id: string
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "POST /api/v1/admin/risk/rules/{rule_id}/versions/{version}/review": {
    rule: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      category: string
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        category: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        condition: {
          all: null
          any: Array<{
            all: null
            any: null
            between: null
            compare: {
              obs: string
              op: string
              value: string
            }
            interpretation: null
            repeated: null
          }>
          between: null
          compare: null
          interpretation: null
          repeated: null
        }
        effective_date: string
        expiry_date: null
        flag_label: string
        follow_up_guidance: Array<string>
        limitations: Array<string>
        missing_data: {
          policy: string
        }
        notes: null
        observations: Array<{
          loinc: null
          max_age_days: number
          method: null
          ref: string
          require_verified_terminology: boolean
          required: boolean
          test_id: string
          unit: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      id: string
      limitations: Array<string>
      retired_at: null
      review_note: null
      rule_id: string
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "GET /api/v1/admin/score/configs": {
    configs: Array<unknown>
    environment: string
    synthetic_configurations_allowed: boolean
  }
  "POST /api/v1/admin/score/configs": {
    config: {
      approval_date: null
      approver_name: null
      approver_user_id: null
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        confidence: {
          bands: Array<unknown>
          method: string
        }
        domains: Array<{
          id: string
          label: string
          weight: string
        }>
        effective_date: string
        expiry_date: null
        formula_id: string
        limitations: Array<string>
        missing_data: {
          min_domain_coverage: string
          min_overall_coverage: string
          min_scored_domains: number
          policy: string
        }
        notes: string
        parameters: Array<{
          domain: string
          id: string
          label: null
          normalization: {
            bands: Array<unknown>
            method: string
            outside_range: string
            points: Array<Array<string>>
          }
          source: string
          test_id: string
          unit: string
          weight: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        recency: {
          max_age_days: number
          policy: string
        }
        scale: {
          decimal_places: number
          max: string
          min: string
        }
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      formula_id: string
      id: string
      limitations: Array<string>
      population: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "POST /api/v1/admin/score/configs/{formula_id}/versions/{version}/retire": {
    config: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        confidence: {
          bands: Array<unknown>
          method: string
        }
        domains: Array<{
          id: string
          label: string
          weight: string
        }>
        effective_date: string
        expiry_date: null
        formula_id: string
        limitations: Array<string>
        missing_data: {
          min_domain_coverage: string
          min_overall_coverage: string
          min_scored_domains: number
          policy: string
        }
        notes: string
        parameters: Array<{
          domain: string
          id: string
          label: null
          normalization: {
            bands: Array<unknown>
            method: string
            outside_range: string
            points: Array<Array<string>>
          }
          source: string
          test_id: string
          unit: string
          weight: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        recency: {
          max_age_days: number
          policy: string
        }
        scale: {
          decimal_places: number
          max: string
          min: string
        }
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      formula_id: string
      id: string
      limitations: Array<string>
      population: string
      retired_at: string
      review_note: null
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "POST /api/v1/admin/score/configs/{formula_id}/versions/{version}/review": {
    config: {
      approval_date: string
      approver_name: string
      approver_user_id: string
      checksum: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      config: {
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        confidence: {
          bands: Array<unknown>
          method: string
        }
        domains: Array<{
          id: string
          label: string
          weight: string
        }>
        effective_date: string
        expiry_date: null
        formula_id: string
        limitations: Array<string>
        missing_data: {
          min_domain_coverage: string
          min_overall_coverage: string
          min_scored_domains: number
          policy: string
        }
        notes: string
        parameters: Array<{
          domain: string
          id: string
          label: null
          normalization: {
            bands: Array<unknown>
            method: string
            outside_range: string
            points: Array<Array<string>>
          }
          source: string
          test_id: string
          unit: string
          weight: string
        }>
        population: {
          age_max_years: null
          age_min_years: null
          description: string
          pregnancy: string
          sex: string
        }
        recency: {
          max_age_days: number
          policy: string
        }
        scale: {
          decimal_places: number
          max: string
          min: string
        }
        synthetic: boolean
        title: string
        version: number
      }
      created_at: string
      created_by: string
      effective_date: string
      expiry_date: null
      formula_id: string
      id: string
      limitations: Array<string>
      population: string
      retired_at: null
      review_note: null
      status: string
      synthetic: boolean
      title: string
      version: number
    }
  }
  "GET /api/v1/admin/security/status": {
    alerts: Array<{
      code: string
      message: string
      severity: string
    }>
    audit_log: {
      last_seal: number
      seals: number
      status: string
      unverifiable: number
    }
    audit_seal_copies: string
    counts: {
      account_mail_failures: number
      accounts_erased: number
      failed_second_factor: number
      failed_sign_ins: number
      rate_limited: number
      refused_missing_role: number
      refused_other_persons_record: number
      role_grants: number
      second_factor_resets: number
      staff_without_second_factor: number
    }
    deletions_overdue: number
    generated_at: string
    last_maintenance: null
    report_queue: {
      oldest_queued_minutes: null
      queued: number
      workers_lost: number
    }
    unlinked_report_files: number
    window_hours: number
  }
  "GET /api/v1/admin/service/suspension": {
    applications: {
      medibot: boolean
      preventvital: boolean
    }
    by_server_setting: boolean
    history: Array<{
      action: string
      actor_email: null | string
      application: string
      at: string
      reason: string
    }>
    last: null | {
      action: string
      actor_user_id: string
      application: string
      at: string
      reason: string
    }
    names: {
      medibot: string
      preventvital: string
    }
    suspended: boolean
  }
  "POST /api/v1/admin/service/suspension": {
    applications: {
      medibot: boolean
      preventvital: boolean
    }
    by_server_setting: boolean
    history: Array<{
      action: string
      actor_email: null | string
      application: string
      at: string
      reason: string
    }>
    last: null | {
      action: string
      actor_user_id: string
      application: string
      at: string
      reason: string
    }
    names: {
      medibot: string
      preventvital: string
    }
    suspended: boolean
  }
  "GET /api/v1/admin/users": {
    page: number
    total: number
    users: Array<{
      created_at: string
      email: string
      id: string
      last_login_at: string
      roles: Array<string>
      second_factor: boolean | null
      status: string
    }>
  }
  "PUT /api/v1/admin/users/{user_id}/roles/{role_name}": {
    setup_code: null | string
    user: {
      created_at: string
      email: string
      id: string
      last_login_at: string
      roles: Array<string>
      second_factor: boolean
      status: string
    }
  }
  "DELETE /api/v1/admin/users/{user_id}/roles/{role_name}": {
    user: {
      created_at: string
      email: string
      id: string
      last_login_at: string
      roles: Array<string>
      second_factor: null
      status: string
    }
  }
  "POST /api/v1/admin/users/{user_id}/second-factor/reset": {
    setup_code: string
    user: {
      created_at: string
      email: string
      id: string
      last_login_at: string
      roles: Array<string>
      second_factor: boolean
      status: string
    }
  }
  "GET /api/v1/assurance/dashboard": {
    claim_verification: {
      adversarial_dev_v1_baseline: {
        detection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        false_rejection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        source: string
      }
      adversarial_dev_v1_post_change: {
        detection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        false_rejection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        source: string
      }
      adversarial_holdout_v1_baseline: {
        detection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        false_rejection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        source: string
      }
      adversarial_holdout_v1_post_change: {
        detection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        false_rejection_rate: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        source: string
      }
    }
    claims: {
      eligible: number
      total: number
    }
    disclaimer: string
    emergency: {
      v1_baseline_independent: {
        independence_note: string
        paths: {
          knowledge_precheck: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
          medibot_chat: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
        }
        source: string
      }
      v1_post_fix_not_independent: {
        independence_note: string
        paths: {
          knowledge_precheck: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
          medibot_chat: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
        }
        source: string
      }
      v2_holdout_first_run: {
        independence_note: string
        paths: {
          knowledge_precheck: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
          medibot_chat: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
        }
        source: string
      }
      v2_post_fix_not_independent: {
        independence_note: string
        paths: {
          knowledge_precheck: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
          medibot_chat: {
            false_negatives: number
            latency_ms_p95: number
            sensitivity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
            specificity: {
              ci95: Array<number>
              k: number
              n: number
              value: number
            }
          }
        }
        source: string
      }
    }
    hazards: {
      open: number
      total: number
    }
    incidents: {
      by_category: Record<string, never>
      by_status: Record<string, never>
      total: number
    }
    lab_extraction: {
      note: string
      overall: {
        critical_error_free: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        file_exact_match: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        flag: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        identity_mismatch_warned: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        numeric_value: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        reference_range: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        row_found: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        row_precision: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        sample_date: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
        unit: {
          ci95: Array<number>
          k: number
          n: number
          value: number
        }
      }
      source: string
    }
    review: {
      decisions_recorded: number
      min_shared_items: number
      pairs: Array<unknown>
      reviewer_pairs_measured: number
    }
    status_levels: Array<{
      authorized: boolean
      capability: string
      category: string
      clinically_reviewed: boolean
      clinically_validated: boolean
      enforcement: string
      gates_passed: number
      gates_required: number
      implemented: boolean
      name: string
      technical_evidence: Array<string>
      technically_verified: boolean
    }>
  }
  "POST /api/v1/assurance/incidents": {
    emergency?: {
      blocks: Array<{
        items?: Array<{
          title: string
          url: string
        } | string>
        kind: string
        level?: string
        ordered?: boolean
        text?: string
        title?: string
      }>
      emergency: {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent: string
      pathway: {
        context: string
        id: string
        review_status: string
        sources: Array<{
          source_id: string
          url: string
        }>
        version: string
      }
      text: string
      title: string
      type: string
    }
    incident: {
      application: string
      capability_id: null
      category: string
      created_at: string
      description: string
      id: string
      reported_severity: string
      status: string
      updated_at: string
    }
    note: string
  }
  "GET /api/v1/assurance/incidents": {
    incidents: Array<{
      application: string
      capability_id: null
      category: string
      created_at: string
      description: string
      id: string
      reported_severity: string
      status: string
      updated_at: string
    }>
  }
  "GET /api/v1/assurance/registry": {
    capabilities: Array<{
      application: string
      category: string
      enforcement: string
      id: string
      implemented_in: Array<string>
      name: string
      required_gates: Array<string>
    }>
    claims: Array<{
      application: string
      capability: string
      category: string
      clinical_approval_status: string
      effective_release_eligibility: string
      evidence: Array<string>
      evidence_status: string
      exact_claim: string
      id: string
      population: string
      regulatory_status: string
      release_eligibility: string
      required_validation: string
    }>
    gates: Array<{
      decider_role: string
      evidence_required: string
      id: string
      independent_of: Array<string>
      name: string
    }>
    hazards: Array<{
      capability: string
      engineer_note?: string
      hazard: string
      id: string
      open_reason: {
        kind: string
        text: string
      }
      probability: string
      residual_risk: string
      severity: string
      status: string
    }>
    intended_use: {
      application: string
      intended_population: string
      intended_purpose: string
      intended_users: Array<string>
      languages: {
        answers: Array<string>
        emergency_signposting_only: Array<string>
      }
      not_intended_for: Array<string>
      pending_decisions: Array<string>
      personalised_clinical_outputs_policy: string
      product: string
      status: string
      status_note: string
      use_environment: string
      version: string
      earlier_version?: string
    }
    intended_uses: {
      medibot: {
        application: string
        intended_population: string
        intended_purpose: string
        intended_users: Array<string>
        languages: {
          answers: Array<string>
          emergency_signposting_only: Array<string>
        }
        not_intended_for: Array<string>
        pending_decisions: Array<string>
        personalised_clinical_outputs_policy: string
        product: string
        status: string
        status_note: string
        use_environment: string
        version: string
        earlier_version?: string
      }
      preventvital: {
        application: string
        intended_population: string
        intended_purpose: string
        intended_users: Array<string>
        languages: {
          answers: Array<string>
          emergency_signposting_only: Array<string>
        }
        not_intended_for: Array<string>
        pending_decisions: Array<string>
        personalised_clinical_outputs_policy: string
        product: string
        status: string
        status_note: string
        use_environment: string
        version: string
        earlier_version?: string
      }
    }
    registry_version: string
  }
  "GET /api/v1/assurance/release-status": {
    capabilities: Array<{
      all_passed: boolean
      application?: null | string
      capability: string
      category: string
      cleared_for_clinical_use: boolean
      enforcement: string
      gates: Array<{
        gate: string
        name: string
        status: string
      }>
      known: boolean
      name: string
    }>
    environment: string
    note: string
  }
  "GET /api/v1/auth/csrf": {
    csrf_token: string
  }
  "POST /api/v1/auth/login": {
    csrf_token: string
    second_factor: null | string
    signed_in: boolean
    user: null | {
      created_at: string
      email: string
      id: string
      roles: Array<string>
    }
  }
  "POST /api/v1/auth/logout": {
    csrf_token: string
    signed_in: boolean
  }
  "GET /api/v1/auth/me": {
    second_factor: null | string
    signed_in: boolean
    user: null | {
      created_at: string
      email: string
      id: string
      roles: Array<string>
    }
  }
  "POST /api/v1/auth/password/change": {
    changed: boolean
    csrf_token: string
  }
  "POST /api/v1/auth/password/reset": {
    reset: boolean
    second_factor_needed: boolean
  }
  "POST /api/v1/auth/password/reset-request": {
    message: string
  }
  "POST /api/v1/auth/register": {
    message: string
  }
  "POST /api/v1/auth/register/confirm": {
    csrf_token: string
    second_factor: null
    signed_in: boolean
    user: {
      created_at: string
      email: string
      id: string
      roles: Array<string>
    }
  }
  "GET /api/v1/auth/second-factor": {
    confirmed_recently: boolean
    next: null
    recovery_codes_left: number
  }
  "POST /api/v1/auth/second-factor/recovery-codes": {
    recovery_codes: Array<string>
  }
  "POST /api/v1/auth/second-factor/setup": {
    qr_png: string
    secret: string
    uri: string
  }
  "POST /api/v1/auth/second-factor/setup/confirm": {
    csrf_token: string
    recovery_codes: Array<string>
    second_factor: null
    signed_in: boolean
    user: {
      created_at: string
      email: string
      id: string
      roles: Array<string>
    }
  }
  "POST /api/v1/auth/second-factor/verify": {
    csrf_token: string
    recovery_codes_left: number
    second_factor: null
    signed_in: boolean
    user: {
      created_at: string
      email: string
      id: string
      roles: Array<string>
    }
  }
  "POST /api/v1/auth/sessions/revoke-others": {
    ended: number
  }
  "GET /api/v1/cardio/assessment": {
    approval_refusals: Array<string>
    assessment_version: string
    cardiac_arrest_note: string
    inputs: {
      age: {
        age_days?: number
        recorded_for?: string
        source_kind?: string
        status: string
      }
      bmi: {
        age_days?: number
        measured_at?: string
        source_kind?: string
        status: string
        unit?: string
      }
      bp_treated: {
        note: string
        status: string
      }
      cardiovascular_history: {
        note?: string
        source_kind?: string
        status: string
      }
      current_smoker: {
        age_days?: number
        recorded_for?: string
        source_kind?: string
        status: string
        unit?: null
      }
      diabetes: {
        source_kind?: string
        status: string
      }
      hdl_mg_dl: {
        status: string
      }
      race_group: {
        note: string
        status: string
      }
      sbp_mmhg: {
        age_days?: number
        measured_at?: string
        source_kind?: string
        status: string
        unit?: string
      }
      sex: {
        reasons?: Array<string>
        source_kind?: string
        status: string
      }
      total_cholesterol_mg_dl: {
        status: string
      }
      total_cholesterol_mmol_l: {
        status: string
      }
    }
    models: Array<{
      applicability_problems: Array<string>
      category: string
      estimate: null | {
        approval_id: string
        coefficients_sha256: string
        confidence_interval: null
        confidence_interval_note: string
        horizon_years: number
        model_version: string
        outcome: string
        risk_percent_1dp: number
      }
      indian_applicability: string
      inputs_missing: Array<string>
      inputs_not_usable: {
        calculation?: Array<string>
        sex?: Array<string>
      }
      inputs_recorded: Array<string>
      inputs_required: Array<string>
      limitations: Array<string>
      model_id: string
      name: string
      state: string
      state_text: string
    }>
    notes: Array<string>
    registry_version: string
  }
  "GET /api/v1/cardio/models": {
    date: string
    models: Array<{
      approval_status: string
      category: string
      development_population: string
      eligibility: {
        age_max?: number | null
        age_min?: number | null
        exclusions?: Array<string>
        note?: string
        population?: string
      }
      equation_provenance: string
      horizon_years: Array<number> | number | null
      implementation_status: string
      indian_applicability: string
      licence: {
        chart_pdf?: string
        holder?: string
        notice?: string
        review?: string
        status: string
      }
      limitations: Array<string>
      model_id: string
      name: string
      personal_use_blockers: Array<string>
      predicted_outcome: null | string
      reference_verification: string
      required_inputs: Array<string>
      validation_evidence: Array<{
        finding?: string
        population: string
        source: string
      }>
      version: string
    }>
    note: string
    prohibited_outcomes: Array<string>
    registry_version: string
  }
  "GET /api/v1/clinical/readiness": {
    approved_rules_available: boolean
    environment: string
    note: string
    synthetic_rules_allowed: boolean
    tests: Array<{
      borderline_interpretation: string
      borderline_rules: Array<unknown>
      critical_value_rules: Array<string>
      critical_value_screening: string
      refused: Array<unknown>
      test_id: string
      test_name: string
    }>
  }
  "GET /api/v1/consents/purposes": {
    purposes: Array<{
      available: boolean
      notice: string
      notice_version: string
      purpose: string
      requires: Array<string>
      title: string
      unavailable_reason: null | string
    }>
  }
  "GET /api/v1/data-quality/observations": {
    observations: Array<{
      comparator: null
      confirmation: string
      loinc_mapping_category: string
      observation_id: string
      provenance: {
        clinically_verified: boolean
        primary: string
        sources: Array<string>
        verification: string
      }
      report_id: string
      sample_date: string
      test_id: string
      test_name: string
      unit: string
      validation: {
        reasons: Array<string>
        status: string
        value_kind: string
      }
      value: string
      version: number
    }>
  }
  "POST /api/v1/data-quality/observations/{obs_id}/amendments": {
    fields: Array<string>
    invalidated: {
      lab_interpretations: number
      program_evaluations: number
      risk_evaluations: number
      vital_score_snapshots: number
    }
    observation_id: string
    version: number
  }
  "GET /api/v1/data-quality/observations/{obs_id}/history": {
    amendments: Array<{
      at: string
      changes: {
        value: {
          from: string
          to: string
        }
      }
      fields: Array<string>
      invalidated: {
        lab_interpretations: number
        program_evaluations: number
        risk_evaluations: number
        vital_score_snapshots: number
      }
      reason: string
      version: number
    }>
    current: {
      comparator: null
      reference_range_text: string
      test_name: string
      unit: string
      value: string
    }
    dates: {
      confirmation: null | string
      correction: string
      entry: string
      measurement: null
      report: null
      sample: string
    }
    observation_id: string
    original: {
      extraction: string
      name: string
      page: number
      printed_flag: string
      reference_range_text: string
      source_document: string
      unit: string
      value: string
    }
    pre_confirmation_corrections: Array<{
      changes: {
        sample_date?: {
          from: string
          to: string
        }
        value?: {
          from: string
          to: string
        }
      }
      created_at: string
      kind: string
      observation_id: null | string
      sequence: number
    }>
    provenance: {
      clinically_verified: boolean
      primary: string
      sources: Array<string>
      verification: string
    }
    report_id: string
    version: number
  }
  "GET /api/v1/data-quality/references": {
    analyte_conversions: {
      clinical_use: string
      entries: Array<{
        evidence: {
          chebi_id?: string
          citation?: string
          equation_as_published?: string
          formula?: string
          label?: string
          molar_mass_g_per_mol?: string
          retrieved: string
          sha256: string
          source: string
          url: string
        }
        kind: string
        note: string
        status: string
        test_ids: Array<string>
      }>
      status: string
      version: string
    }
    freshness: {
      statement: string
      status: string
      tests: Array<{
        approved: boolean
        max_age_days: null
        policy_version?: string
        references: Array<{
          page_sha256?: string
          paraphrase?: string
          population: string
          quote?: string
          read_from: string
          source: string
          source_sha256?: string
          url: string
        }>
        test_id: string
        text_status?: string
        use: string
      }>
    }
  }
  "GET /api/v1/data-quality/review": {
    groups: Array<{
      allowed_decisions: Array<string>
      decision: null | {
        at: string
        decision: string
        item_id: string
        kept_observation_id: null | string
        sequence: number
      }
      group_id: string
      kind: string
      observations: Array<{
        comparator: null
        confirmed_at: string
        exclusion_reason: null | string
        observation_id: string
        report_id: string
        unit: string
        used_in_calculations: boolean
        value: string
      }>
      reasons: Array<string>
      review_status: string
      sample_date: string
      test_id: string
    }>
  }
  "POST /api/v1/data-quality/review/{group_id}/decision": {
    decision: string
    group_id: string
    sequence: number
    status: string
  }
  "GET /api/v1/data-quality/summary": {
    laboratory: {
      amended_after_confirmation?: number
      by_provenance?: {
        patient_confirmed?: number
        patient_corrected?: number
      }
      categories?: {
        cholesterol_total?: number
        glucose_fasting?: number
        hba1c?: number
        hdl_cholesterol?: number
        ldl_cholesterol?: number
        triglycerides?: number
      }
      confirmed?: number
      conflict_groups?: number
      conflict_groups_needing_review?: number
      corrected_records?: number
      duplicate_groups?: number
      duplicate_groups_needing_review?: number
      excluded_at_review?: number
      incompatible_histories?: Array<unknown>
      missing?: string
      needing_correction?: number
      readiness?: {
        health_risk: {
          considered: number
          eligible: number
          excluded_by_reason: {
            conflicting_records?: number
            duplicate_record?: number
          }
        }
        patient_analytics: {
          considered: number
          eligible: number
          excluded_by_reason: {
            conflicting_records?: number
            duplicate_record?: number
          }
        }
        preventive_programs: {
          considered: number
          eligible: number
          excluded_by_reason: {
            conflicting_records?: number
            duplicate_record?: number
          }
        }
        trend_chart: {
          considered: number
          eligible: number
          excluded_by_reason: {
            conflicting_records?: number
            duplicate_record?: number
          }
        }
        vital_score: {
          considered: number
          eligible: number
          excluded_by_reason: {
            conflicting_records?: number
            duplicate_record?: number
          }
        }
      }
      reports?: number
      status: string
      total_observations?: number
      unconfirmed?: number
      validation?: {
        valid?: number
      }
      validation_reasons?: Record<string, never>
    }
    model_version: string
    notice: string
    readiness_version: string
    service_version: string
    unit_registry_version: string
    vitals: {
      missing: string
      status: string
    }
  }
  "GET /api/v1/data-quality/terminology": {
    counts: {
      ambiguous: number
      candidate: number
      method_specific: number
      unmapped: number
      verified_exact: number
    }
    loinc_release_checked: string
    mappings: Array<{
      candidates: Array<string>
      category: string
      loinc: null | string
      name: string
      open_questions: Array<string>
      release_check: string
      test_id: string
    }>
    release_checked: number
    status: string
    version: string
  }
  "GET /api/v1/data-quality/trends/{test_id}": {
    compatibility_version: string
    excluded_count: number
    notice: string
    order: string
    plot_unit: string
    plotted_count: number
    points: Array<{
      change_from_previous: null
      comparator: null
      compatibility: null | string
      excluded_reason: null | string
      observation_id: string
      plot_value: null | string
      plotted: boolean
      range_comparison: string
      range_in_other_unit: boolean
      range_used: {
        high: null | string
        high_inclusive: boolean
        low: null | string
        low_inclusive: boolean
      }
      report_id: string
      reported_range: string
      sample_date: string
      transformation: null
      unit_as_reported: string
      value_as_reported: string
    }>
    test_id: string
    test_name: string
    trend_assessment: null
    trend_assessment_status: string
  }
  "GET /api/v1/data-quality/units": {
    never_equivalent: Array<{
      reason: string
      units: Array<string>
    }>
    registry_id: string
    rounding_policy: {
      analyte_specific: string
      exact_power_of_ten: string
      id: string
      other_exact_factors: string
    }
    ucum_source: {
      attribution: string
      retrieved_from: string
      retrieved_on: string
      revision_date: string
      sha256: string
      title: string
      ucum_version: string
      use: string
    }
    units: Record<string, {
      derivation: string
      dimension: string
      ucum: string
    }>
    version: string
  }
  "GET /api/v1/experience/body-systems": {
    notice: string
    review_note: string
    review_status: string
    systems: Array<{
      id: string
      lab_tests: Array<string>
      map_region: string
      name: string
      system: string
    }>
    version: string
  }
  "GET /api/v1/experience/body-systems/{system_id}": {
    anatomy: null | {
      drawing: string
      places: Array<{
        id: string
        name: string
        number: number
        review_state: string
        sentence: null | {
          quote: string
          source: {
            chunk_id: string
            doc_key: string
            license: null | string
            organization: string
            publication_date: null | string
            review_status: string
            section: null | string
            title: string
            url: null | string
          }
        }
        sentence_status: string
        x: number
        y: number
      }>
    }
    conditions: Array<{
      condition_id: string
      name: string
      prevention_sections: number
      sources: number
    }>
    function: Array<{
      quote: string
      source: {
        chunk_id: string
        doc_key: string
        license: string
        organization: string
        publication_date: null
        review_status: string
        section: null
        title: string
        url: null
      }
    }>
    function_status: string
    grouping_review_status: string
    id: string
    illustrations: Array<string>
    lab_tests: Array<{
      name: string
      test_id: string
    }>
    measurements: Array<{
      kind: string
      label: string
    }>
    name: string
    notice: string
    system: string
    vita_questions: Array<string>
  }
  "GET /api/v1/experience/care": {
    items: Array<{
      created_at: string
      due_at: null | string
      id: string
      kind: string
      notes: null | string
      past_due: boolean
      place: null | string
      recorded_by: string
      status: string
      title: string
      updated_at: string
    }>
    note: string
  }
  "POST /api/v1/experience/care": {
    emergency?: {
      blocks: Array<{
        items?: Array<string>
        kind: string
        level?: string
        text?: string
        title?: string
      }>
      emergency: {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent: string
      text: string
      title: string
      type: string
    }
    item: {
      created_at: string
      due_at: null | string
      id: string
      kind: string
      notes: null | string
      past_due: boolean
      place: null | string
      recorded_by: string
      status: string
      title: string
      updated_at: string
    }
  }
  "PATCH /api/v1/experience/care/{item_id}": {
    item: {
      created_at: string
      due_at: string
      id: string
      kind: string
      notes: string
      past_due: boolean
      place: string
      recorded_by: string
      status: string
      title: string
      updated_at: string
    }
  }
  "DELETE /api/v1/experience/care/{item_id}": {
    status: string
  }
  "GET /api/v1/experience/le8-readiness": {
    blocked_by: Array<string>
    indian_applicability: string
    limitations: Array<string>
    metric_count: number
    metrics: Array<{
      inputs: Array<{
        date: null
        explanation?: string
        key: string
        label: string
        reasons: Array<unknown>
        status: string
      }>
      label: string
      metric: string
      status: string
    }>
    name: string
    notice: string
    recorded: number
    status: string
    version: string
  }
  "GET /api/v1/experience/reports/compare": {
    compared: number
    first: {
      confirmed_at: string
      created_at: string
      id: string
      lab_name: string
      sample_date: string
      source: string
      status: string
    }
    lab_critical: Array<unknown>
    notice: string
    rows: Array<{
      change: null | {
        assessment: null
        delta: string
        first_plot_value: string
        percent: {
          reason: null | string
          value: null | string
        }
        second_plot_value: string
        unit: string
      }
      first: {
        comparator: null
        comparison: string
        lab_critical: boolean
        name_on_report: string
        observation_id: string
        printed_flag: null | string
        printed_flag_text: null | string
        reported_range: string
        sample_date: string
        unit: string
        value: string
      }
      key: string
      name: string
      not_compared_reason: null | string
      ranges_differ: boolean
      repeats: {
        first: number
        second: number
      }
      second: null | {
        comparator: null
        comparison: string
        lab_critical: boolean
        name_on_report: string
        observation_id: string
        printed_flag: null | string
        printed_flag_text: null | string
        reported_range: string
        sample_date: string
        unit: string
        value: string
      }
      test_id: string
    }>
    second: {
      confirmed_at: string
      created_at: string
      id: string
      lab_name: string
      sample_date: string
      source: string
      status: string
    }
    total: number
  }
  "GET /api/v1/health/calculations": {
    calculations: Array<{
      calculated_at: string
      days_between_inputs: number
      formula: string
      formula_version: string
      id: string
      inputs: Array<{
        kind: string
        measured_at: string
        observation_id: string
        source_kind: string
        unit: string
        value: string
      }>
      interpretation: null
      kind: string
      limitations: Array<string>
      unit: string
      uses_self_estimate: boolean
      value: string
    }>
  }
  "GET /api/v1/health/catalogue": {
    catalogue_version: string
    consent_purposes: Array<{
      notice: string
      notice_version: string
      purpose: string
      requires: Array<string>
      title: string
    }>
    emergency_reminder: string
    entry_limits_note: string
    family: {
      age_at_onset: Array<number | string>
      condition: Array<Array<string> | string>
      condition_other: Array<number | string>
      diagnosed_by_clinician: Array<Array<string> | string>
      note: Array<number | string>
      relative: Array<Array<string> | string>
    }
    goal_categories: Array<string>
    goal_metrics: {
      moderate_minutes_per_week: string
      readings_per_week: string
      sitting_hours_per_day: string
      sleep_duration_hours: string
      steps_per_day: string
      vigorous_minutes_per_week: string
      waist_circumference: string
      weight: string
    }
    history: {
      allergy: {
        note: Array<number | string>
        reaction: Array<number | string>
        severity_as_reported: Array<Array<string> | string>
        substance: Array<number | string>
      }
      cardiac_event: {
        event_type: Array<Array<string> | string>
        note: Array<number | string>
        year: Array<number | string>
      }
      cardiovascular: {
        diagnosed_by_clinician: Array<Array<string> | string>
        name: Array<number | string>
        note: Array<number | string>
        status: Array<Array<string> | string>
        year_diagnosed: Array<number | string>
      }
      condition: {
        diagnosed_by_clinician: Array<Array<string> | string>
        name: Array<number | string>
        note: Array<number | string>
        status: Array<Array<string> | string>
        year_diagnosed: Array<number | string>
      }
      diabetes: {
        diabetes_type: Array<Array<string> | string>
        diagnosed_by_clinician: Array<Array<string> | string>
        note: Array<number | string>
        status: Array<Array<string> | string>
        year_diagnosed: Array<number | string>
      }
      hypertension: {
        diagnosed_by_clinician: Array<Array<string> | string>
        note: Array<number | string>
        status: Array<Array<string> | string>
        year_diagnosed: Array<number | string>
      }
      medication: {
        name: Array<number | string>
        note: Array<number | string>
        prescribed_by_clinician: Array<Array<string> | string>
        reason: Array<number | string>
        still_taking: Array<Array<string> | string>
      }
    }
    history_label: string
    kinds: Array<{
      components: Array<{
        canonical_unit: string
        entry_limits: Array<string>
        key: string
        label: string
        units: Array<string>
      }>
      context: {
        arm?: Array<string>
        clothing?: Array<string>
        position?: Array<string>
        setting: Array<string>
        supplemental_oxygen?: Array<string>
      }
      context_ints: {
        rested_minutes?: Array<number>
      }
      kind: string
      label: string
      methods: Array<string>
    }>
    lifestyle: {
      alcohol: {
        drinking_days_per_week: Array<number | string>
        drinks_per_drinking_day: Array<number | string>
        note: Array<number | string>
        status: Array<Array<string> | string>
      }
      diet: {
        adds_salt_at_table: Array<Array<string> | string>
        eating_pattern: Array<Array<string> | string>
        fried_or_packaged_snacks_per_week: Array<number | string>
        fruit_servings_per_day: Array<number | string>
        meals_from_outside_per_week: Array<number | string>
        note: Array<number | string>
        sugary_drinks_per_week: Array<number | string>
        vegetable_servings_per_day: Array<number | string>
      }
      physical_activity: {
        activity_types: Array<Array<string> | string>
        moderate_minutes_per_week: Array<number | string>
        muscle_strengthening_days_per_week: Array<number | string>
        note: Array<number | string>
        steps_per_day: Array<number | string>
        vigorous_minutes_per_week: Array<number | string>
      }
      sedentary: {
        note: Array<number | string>
        screen_hours_per_day: Array<number | string>
        sitting_hours_per_day: Array<number | string>
      }
      sleep: {
        duration_hours: Array<number | string>
        note: Array<number | string>
        quality: Array<Array<string> | string>
      }
      smokeless_tobacco: {
        note: Array<number | string>
        products: Array<Array<string> | string>
        quit_year: Array<number | string>
        status: Array<Array<string> | string>
        times_per_day: Array<number | string>
      }
      stress: {
        level: Array<Array<string> | string>
        main_sources: Array<Array<string> | string>
        note: Array<number | string>
      }
      tobacco: {
        amount_per_day: Array<number | string>
        note: Array<number | string>
        products: Array<Array<string> | string>
        quit_year: Array<number | string>
        status: Array<Array<string> | string>
      }
    }
    lifestyle_notice: string
    premature_cvd_answers: Array<string>
    premature_cvd_question: string
  }
  "GET /api/v1/health/completeness": {
    consents: {
      health_tracking: boolean
      medical_history_storage: boolean
    }
    item_count: number
    items: Array<{
      answer?: null
      count?: number
      days_since_last?: null
      item: string
      label: string
      last_recorded?: null | string
      pending_confirmation?: number
      section: string
      state: string
    }>
    note: string
    recorded_count: number
  }
  "GET /api/v1/health/cvd-input-readiness": {
    inputs: {
      age: {
        status: string
      }
      bmi: {
        measured_at?: string
        source_kind?: string
        status: string
      }
      diabetes_history: {
        source_kind?: string
        status: string
      }
      sex: {
        status: string
      }
      smoking_status: {
        recorded_for?: string
        source_kind?: string
        status: string
      }
      systolic_bp: {
        measured_at?: string
        source_kind?: string
        status: string
      }
      total_cholesterol: {
        status: string
      }
    }
    laboratory_model_inputs_missing: Array<string>
    laboratory_model_inputs_recorded: Array<string>
    model_status: string
    model_status_text: string
    non_laboratory_model_inputs_missing: Array<string>
    non_laboratory_model_inputs_recorded: Array<string>
    notes: Array<string>
    risk_estimate: null
    source: {
      derivation_population: string
      evidence_id: string
      lab_based_inputs: string
      non_lab_inputs: string
      title: string
    }
  }
  "GET /api/v1/health/family-history": {
    entries: Array<{
      answer?: string
      created_at: string
      details?: {
        age_at_onset: number
        condition: string
        relative: string
      }
      entry_type: string
      id: string
      premature_definition_applied: boolean
      question?: string
      reported_by: string
      updated_at: string
      verified: boolean
    }>
  }
  "POST /api/v1/health/family-history": {
    entry: {
      answer?: string
      created_at: string
      details?: {
        age_at_onset?: number
        condition: string
        relative: string
      }
      entry_type: string
      id: string
      premature_definition_applied: boolean
      question?: string
      reported_by: string
      updated_at: string
      verified: boolean
    }
  }
  "PATCH /api/v1/health/family-history/{obj_id}": {
    entry: {
      answer: string
      created_at: string
      entry_type: string
      id: string
      premature_definition_applied: boolean
      question: string
      reported_by: string
      updated_at: string
      verified: boolean
    }
  }
  "DELETE /api/v1/health/family-history/{obj_id}": {
    deleted: number
  }
  "GET /api/v1/health/goals": {
    goals: Array<{
      category: string
      checkins: Array<unknown>
      created_at: string
      direction: string
      id: string
      metric: string
      progress: {
        direction: string
        latest_at: string
        latest_value: string
        note: string
        remaining: string
        status: string
        target_value: string
        unit: string
      }
      set_by: string
      status: string
      target_value: string
      title: string
      unit: string
      updated_at: string
    }>
  }
  "POST /api/v1/health/goals": {
    goal: {
      category: string
      checkins: Array<unknown>
      created_at: string
      direction?: string
      id: string
      metric?: string
      progress?: {
        direction: string
        latest_at: null
        latest_value: null
        missing: string
        note: string
        status: string
        target_value: string
        unit: string
      }
      set_by: string
      status: string
      target_value?: string
      title: string
      unit?: string
      updated_at: string
    }
  }
  "PATCH /api/v1/health/goals/{goal_id}": {
    goal: {
      category: string
      checkins: Array<{
        at: string
        id: string
        note: string
        self_assessment: string
      }>
      created_at: string
      direction: string
      id: string
      metric: string
      progress: {
        direction: string
        latest_at: string
        latest_value: string
        note: string
        remaining: string
        status: string
        target_value: string
        unit: string
      }
      set_by: string
      status: string
      target_value: string
      title: string
      unit: string
      updated_at: string
    }
  }
  "DELETE /api/v1/health/goals/{goal_id}": {
    deleted: number
  }
  "POST /api/v1/health/goals/{goal_id}/checkins": {
    goal: {
      category: string
      checkins: Array<{
        at: string
        id: string
        note: null | string
        self_assessment: string
      }>
      created_at: string
      direction?: string
      id: string
      metric?: string
      progress?: {
        direction: string
        latest_at: string
        latest_value: string
        note: string
        remaining: string
        status: string
        target_value: string
        unit: string
      }
      set_by: string
      status: string
      target_value?: string
      title: string
      unit?: string
      updated_at: string
    }
  }
  "GET /api/v1/health/history": {
    entries: Array<{
      category: string
      created_at: string
      details: {
        diabetes_type?: string
        diagnosed_by_clinician?: string
        name?: string
        severity_as_reported?: string
        substance?: string
        year_diagnosed?: number
      }
      id: string
      label: string
      none_reported: boolean
      reported_by: string
      updated_at: string
      verified: boolean
    }>
  }
  "POST /api/v1/health/history": {
    entry: {
      category: string
      created_at: string
      details?: {
        diabetes_type?: string
        diagnosed_by_clinician?: string
        event_type?: string
        name?: string
        note?: string
        severity_as_reported?: string
        status?: string
        still_taking?: string
        substance?: string
        year?: number
        year_diagnosed?: number
      }
      id: string
      label: string
      none_reported: boolean
      reported_by: string
      updated_at: string
      verified: boolean
    }
  }
  "PATCH /api/v1/health/history/{obj_id}": {
    entry: {
      category: string
      created_at: string
      details: {
        diabetes_type: string
      }
      id: string
      label: string
      none_reported: boolean
      reported_by: string
      updated_at: string
      verified: boolean
    }
  }
  "DELETE /api/v1/health/history/{obj_id}": {
    deleted: number
  }
  "GET /api/v1/health/lifestyle": {
    entries: Array<{
      answers: {
        duration_hours: string
        quality: string
      }
      created_at: string
      domain: string
      id: string
      recorded_for: string
      reported_by: string
      updated_at: string
    }>
  }
  "POST /api/v1/health/lifestyle": {
    entry: {
      answers: {
        drinking_days_per_week?: number
        duration_hours?: string
        moderate_minutes_per_week?: number
        products?: Array<string>
        quality?: string
        status?: string
        times_per_day?: number
      }
      created_at: string
      domain: string
      id: string
      recorded_for: string
      reported_by: string
      updated_at: string
    }
  }
  "PATCH /api/v1/health/lifestyle/{obj_id}": {
    entry: {
      answers: {
        quit_year: number
        status: string
      }
      created_at: string
      domain: string
      id: string
      recorded_for: string
      reported_by: string
      updated_at: string
    }
  }
  "DELETE /api/v1/health/lifestyle/{obj_id}": {
    deleted: number
  }
  "GET /api/v1/health/trends": {
    kind: string
    label: string
    missing: null | string
    note: string
    points: Array<{
      id: string
      measured_at: string
      method: string
      source_kind: string
      values: {
        diastolic: string
        systolic: string
      }
    }>
    series: {
      diastolic?: {
        label: string
        summary: null | {
          count: number
          difference_latest_minus_first?: string
          difference_note?: string
          first: {
            at: string
            value: string
          }
          latest: {
            at: string
            value: string
          }
          max: string
          mean: string
          min: string
        }
        unit: string
      }
      systolic?: {
        label: string
        summary: null | {
          count: number
          difference_latest_minus_first?: string
          difference_note?: string
          first: {
            at: string
            value: string
          }
          latest: {
            at: string
            value: string
          }
          max: string
          mean: string
          min: string
        }
        unit: string
      }
      value?: {
        label: string
        summary: null
        unit: string
      }
    }
    source: null
    sources: {
      device_imported?: number
      self_reported?: number
    }
    window_days: null
  }
  "GET /api/v1/health/vitals": {
    emergency_reminder: string
    observations: Array<{
      context: {
        arm?: string
        position?: string
        rested_minutes?: number
        setting?: string
      }
      device: null
      entered: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: null | string
        verification: string
      }
      values: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
    }>
    page?: number
    per_page?: number
    total?: number
    page_size?: number
  }
  "POST /api/v1/health/vitals": {
    emergency?: {
      blocks: Array<{
        items?: Array<string>
        kind: string
        level?: string
        text?: string
        title?: string
      }>
      emergency: {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent: string
      text: string
      title: string
      type: string
    }
    emergency_reminder: string
    observation: {
      context: {
        arm?: string
        position?: string
        rested_minutes?: number
        setting?: string
      }
      device: null
      entered: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null | string
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: null
        verification: string
      }
      values: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
    }
  }
  "GET /api/v1/health/vitals/{obs_id}": {
    events: Array<{
      action: string
      at: string
      by: string
      channel: string
      details: null | {
        previous_source_kind?: string
        reason?: string
        superseded_by?: string
        supersedes?: string
      }
      observation_id: string
    }>
    versions: Array<{
      context: {
        arm?: string
        position?: string
        rested_minutes?: number
        setting?: string
      }
      device: null
      entered: {
        diastolic: {
          unit: string
          value: string
        }
        systolic: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null | string
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: null | string
        verification: string
      }
      values: {
        diastolic: {
          unit: string
          value: string
        }
        systolic: {
          unit: string
          value: string
        }
      }
    }>
  }
  "DELETE /api/v1/health/vitals/{obs_id}": {
    deleted: number
  }
  "POST /api/v1/health/vitals/{obs_id}/confirm": {
    observation: {
      context: {
        arm: string
        position: string
        rested_minutes: number
        setting: string
      }
      device: {
        model: string
        name: string
      }
      entered: {
        diastolic: {
          unit: string
          value: string
        }
        systolic: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: null
        verification: string
      }
      values: {
        diastolic: {
          unit: string
          value: string
        }
        systolic: {
          unit: string
          value: string
        }
      }
    }
  }
  "POST /api/v1/health/vitals/{obs_id}/corrections": {
    observation: {
      context: Record<string, never>
      device: null
      entered: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: string
        verification: string
      }
      values: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
    }
  }
  "POST /api/v1/health/vitals/import": {
    imported: Array<{
      context: {
        arm?: string
        position?: string
        rested_minutes?: number
        setting?: string
      }
      device: {
        model?: string
        name: string
      }
      entered: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
      id: string
      kind: string
      label: string
      measured_at: string
      method: string
      note: null
      provenance: {
        confirmation: string
        independently_verified: boolean
        recorded_at: string
        source_kind: string
        status: string
        supersedes_id: null
        verification: string
      }
      values: {
        diastolic?: {
          unit: string
          value: string
        }
        systolic?: {
          unit: string
          value: string
        }
        value?: {
          unit: string
          value: string
        }
      }
    }>
    message: string
    status: string
  }
  "POST /api/v1/knowledge/ask": {
    abstention?: {
      explanation: string
      next_steps: Array<string>
      reason: string
    }
    answer: null | {
      sentences: Array<{
        citations: Array<number>
        text: string
      }>
    }
    citations: Array<{
      applicability: Array<unknown>
      chunk_id: string
      content_kind: null
      doc_key: string
      excerpt: string
      geography: Array<unknown>
      n: number
      organization: string
      page: null
      population: Array<unknown>
      publication_date: null | string
      review_status: string
      section: string
      source_url: string
      title: string
      version: number
    }>
    content_release?: {
      policy: string
      reason: string
      status: string
    }
    disclaimer: string
    emergency_banner?: string
    evidence_notes?: Array<unknown>
    generation?: {
      dropped_sentences: Record<string, never>
      fallback_reason: null
      mode: string
      provider: string
    }
    latency_ms: number
    notice?: null
    query_class: string
    response?: {
      blocks: Array<{
        items?: Array<{
          title: string
          url: string
        } | string>
        kind: string
        level?: string
        ordered?: boolean
        text?: string
        title?: string
      }>
      content_refs?: Record<string, string>
      content_release?: {
        instructions: string
        policy: string
        reason: null | string
        released: number
        status: string
        total: number
      }
      emergency: null | {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent?: string
      language_notice?: string
      pathway?: {
        context: string
        id: string
        review_status: string
        sources: Array<{
          source_id: string
          url: string
        }>
        version: string
      }
      text: string
      title: string
      type: string
    }
    retrieval?: {
      candidates: number
      collection: string
      embedding_model: string
      latency_ms: number
      mode: string
      notes: Array<string>
      semantic_available: boolean
    }
    safety?: {
      emergency_context: null | string
      reason: string
    }
    scope?: {
      reason: string
    }
    status: string
    topic_notices?: Array<string>
    unreviewed: boolean
  }
  "GET /api/v1/knowledge/categories": {
    categories: Array<{
      category: string
      documents: number
    }>
    note: string
  }
  "GET /api/v1/knowledge/chunks/{chunk_id}": {
    chunk: {
      chunk_id: string
      flags: Array<unknown>
      page: null
      section: string
      seq: number
      text: string
    }
    source: {
      category: string
      checksum: string
      chunk_count: number
      cited_sources: Array<{
        title: string
        url: string
      }> | null
      doc_key: string
      file_format: string
      guideline_version: null
      ingested_at: string
      language: string
      license: string
      organization: string
      publication_date: null | string
      review_status: string
      reviewed_at: string
      source_url: string
      title: string
      version: number
    }
  }
  "GET /api/v1/knowledge/health": {
    documents: {
      approved: number
      pending_review: number
      rejected: number
    }
    embedding_backend: string
    embedding_model: string
    llm_provider: string
    ready: boolean
    semantic_model: boolean
    unreviewed_allowed: boolean
    vector_store_ok: boolean
  }
  "GET /api/v1/knowledge/ready": {
    ready: boolean
  }
  "GET /api/v1/knowledge/sources": {
    count: number
    sources: Array<{
      category: string
      checksum: string
      chunk_count: number
      cited_sources: null
      doc_key: string
      file_format: string
      guideline_version: null
      ingested_at: string
      language: string
      license: string
      organization: string
      publication_date: string
      review_status: string
      reviewed_at: string
      source_url: string
      title: string
      version: number
    }>
  }
  "GET /api/v1/knowledge/sources/{doc_key}": {
    chunks: Array<{
      chunk_id: string
      page: null
      section: string
      seq: number
    }>
    source: {
      category: string
      checksum: string
      chunk_count: number
      cited_sources: Array<{
        title: string
        url: string
      }> | null
      doc_key: string
      file_format: string
      guideline_version: null
      ingested_at: string
      language: string
      license: string
      organization: string
      publication_date: null | string
      review_status: string
      reviewed_at: string
      source_url: string
      title: string
      version: number
    }
  }
  "GET /api/v1/knowledge/topics": {
    biomarkers: number
    categories: Array<{
      category: string
      conditions: Array<{
        approved_sources: number
        condition_id: string
        name: string
        sources: number
      }>
    }>
    note: string
  }
  "GET /api/v1/knowledge/topics/{condition_id}": {
    applicability_note: string
    category: string
    condition_id: string
    counts: {
      complete: number
      missing: number
      partial: number
    }
    dimensions: {
      causes: {
        sections: Array<unknown>
        status: string
      }
      children_adolescents: {
        sections: Array<unknown>
        status: string
      }
      complications: {
        sections: Array<unknown>
        status: string
      }
      cost_access: {
        sections: Array<unknown>
        status: string
      }
      definition: {
        sections: Array<unknown>
        status: string
      }
      diagnosis: {
        sections: Array<unknown>
        status: string
      }
      diet_nutrition: {
        sections: Array<unknown>
        status: string
      }
      emergency_warning_signs: {
        sections: Array<unknown>
        status: string
      }
      epidemiology: {
        sections: Array<unknown>
        status: string
      }
      genetics_family_history: {
        sections: Array<unknown>
        status: string
      }
      global_guidance: {
        sections: Array<unknown>
        status: string
      }
      health_equity: {
        sections: Array<unknown>
        status: string
      }
      how_it_develops: {
        sections: Array<unknown>
        status: string
      }
      india_specific_evidence: {
        sections: Array<unknown>
        status: string
      }
      medicines_information: {
        sections: Array<unknown>
        status: string
      }
      monitoring_follow_up: {
        sections: Array<unknown>
        status: string
      }
      older_adults: {
        sections: Array<unknown>
        status: string
      }
      physical_activity: {
        sections: Array<unknown>
        status: string
      }
      pregnancy: {
        sections: Array<unknown>
        status: string
      }
      prevention: {
        sections: Array<unknown>
        status: string
      }
      procedures_devices: {
        sections: Array<unknown>
        status: string
      }
      prognosis_outlook: {
        sections: Array<unknown>
        status: string
      }
      public_health_programmes: {
        sections: Array<unknown>
        status: string
      }
      recovery_rehabilitation: {
        sections: Array<unknown>
        status: string
      }
      related_conditions: {
        sections: Array<unknown>
        status: string
      }
      research_clinical_trials: {
        sections: Array<unknown>
        status: string
      }
      risk_assessment_tools: {
        sections: Array<unknown>
        status: string
      }
      risk_factors: {
        sections: Array<unknown>
        status: string
      }
      screening: {
        sections: Array<unknown>
        status: string
      }
      self_management: {
        sections: Array<unknown>
        status: string
      }
      sex_specific: {
        sections: Array<unknown>
        status: string
      }
      sleep_stress: {
        sections: Array<unknown>
        status: string
      }
      summary_key_points: {
        sections: Array<unknown>
        status: string
      }
      symptoms: {
        sections: Array<unknown>
        status: string
      }
      tests_investigations: {
        sections: Array<unknown>
        status: string
      }
      tobacco_alcohol: {
        sections: Array<unknown>
        status: string
      }
      treatment_overview: {
        sections: Array<unknown>
        status: string
      }
      types_classification: {
        sections: Array<unknown>
        status: string
      }
      weight: {
        sections: Array<unknown>
        status: string
      }
      when_to_see_provider: {
        sections: Array<unknown>
        status: string
      }
    }
    missing_note: string
    name: string
    sources: Array<unknown>
  }
  "GET /api/v1/labs/catalogue": {
    review: {
      conversions: string
      loinc: string
      names: string
      status: string
      thresholds: string
    }
    tests: Array<{
      aliases: Array<string>
      canonical_unit: string
      id: string
      loinc: null | string
      loinc_display: null | string
      loinc_note: null | string
      name: string
      units: Array<string>
    }>
    version: string
  }
  "GET /api/v1/labs/observations": {
    observations: Array<{
      canonical_unit: null | string
      canonical_value: null | string
      comparator: null
      confirmed_at: string
      counted: boolean
      loinc: null | string
      observation_id: string
      printed_flag: null | string
      printed_flag_text: null | string
      reference_range_text: null | string
      report_id: string
      sample_date: string
      scorable: boolean
      test_id: null | string
      test_name: string
      typed_by_user: boolean
      unit: string
      value: string
    }>
    page?: number
    per_page?: number
    total?: number
    page_size?: number
  }
  "GET /api/v1/labs/observations/{obs_id}/card": {
    basis: string
    calculated_at: string
    clinical_review_status: {
      comparison: string
      education: string
      rules: string
    }
    clinical_rules_applied: Array<unknown>
    comparator: null
    confirmed_value: string
    critical_screening: {
      message: string
      status: string
    }
    deterministic_comparison: {
      basis: string
      comparator: null
      explanation: string
      range_text: string
      range_unit: string
      range_unit_assumed: boolean
      range_used: {
        high: null | string
        high_inclusive: boolean
        low: null | string
        low_inclusive: boolean
      }
      reason: null
      state: string
      unit: string
      value_used: string
    }
    education: {
      citations: Array<{
        applicability: Array<unknown>
        chunk_id: string
        content_kind: null
        doc_key: string
        excerpt: string
        geography: Array<unknown>
        n: number
        organization: string
        page: null
        population: Array<unknown>
        publication_date: null
        review_status: string
        section: string
        source_url: string
        title: string
        version: number
      }>
      evidence_review_status?: string
      message: null | string
      notice?: null
      query_basis?: string
      reason?: string
      sentences: Array<{
        citations: Array<number>
        text: string
      }>
      status: string
    }
    engine_version: string
    history: Array<{
      change_from_previous: null
      comparator: null
      compatibility: null | string
      excluded_reason: null | string
      observation_id: string
      plot_value: null | string
      plotted: boolean
      range_comparison: string
      range_in_other_unit: boolean
      range_used: {
        high: null | string
        high_inclusive: boolean
        low: null | string
        low_inclusive: boolean
      }
      report_id: string
      reported_range: string
      sample_date: string
      transformation: null
      unit_as_reported: string
      value_as_reported: string
    }>
    interpretation_id: string
    limitations: Array<{
      code: string
      text: string
    }>
    observation_id: string
    printed_flag: {
      flag: null | string
      printed_critical: boolean
      text: null | string
    }
    reported_range: string
    result_state: string
    sample_date: string
    test: {
      catalogue_name: string
      loinc: null | string
      name_on_report: string
      test_id: string
    }
    unit: string
  }
  "GET /api/v1/labs/observations/{obs_id}/interpretation": {
    basis: string
    calculated_at: string
    engine_version: string
    evidence_chunk_ids: Array<string>
    inputs: {
      canonical_unit: string
      canonical_value: string
      comparator: null
      loinc: string
      printed_flag: string
      printed_flag_text: string
      reference_range_text: string
      sample_date: string
      test_id: string
      test_name: string
      unit: string
      value: string
    }
    interpretation_id: string
    limitations: Array<{
      code: string
      text: string
    }>
    observation_id: string
    population_used: null | {
      age_years: number | null
      pregnancy: null
      sex: null
    }
    range_used: {
      high: string
      high_inclusive: boolean
      low: string
      low_inclusive: boolean
    }
    refused_rule_codes: Array<unknown>
    report_id: string
    result: {
      basis: string
      clinical_rules: {
        borderline: {
          status: string
        }
        critical_value: {
          message: string
          status: string
        }
        rules: Array<{
          approval_date: string
          approver_name: string
          checksum: string
          effective_date: string
          kind: string
          label: null | string
          limitations: Array<string>
          outcome: string
          population: string
          reason: null | string
          rule_id: string
          source_references: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          unit_used?: string
          value_used?: string
          version: number
        }>
      }
      engine_version: string
      lab_printed_flag: {
        flag: string
        printed_critical: boolean
        text: string
      }
      limitations: Array<{
        code: string
        text: string
      }>
      reference_comparison: {
        basis: string
        comparator: null
        explanation: string
        range_text: string
        range_unit: string
        range_unit_assumed: boolean
        range_used: {
          high: string
          high_inclusive: boolean
          low: string
          low_inclusive: boolean
        }
        reason: null
        state: string
        unit: string
        value_used: string
      }
      result_state: string
    }
    result_state: string
    rule_snapshots: Array<{
      approval_date: string
      approver_name: string
      checksum: string
      config: {
        bands: Array<{
          high: string
          high_inclusive: boolean
          label: string
          low: string
          low_inclusive: boolean
        }>
        critical_high: null | string
        critical_high_inclusive: boolean
        critical_low: null
        critical_low_inclusive: boolean
        effective_date: string
        kind: string
        limitations: Array<string>
        method: null
        notes: null
        population: {
          age_max_years: null
          age_min_years: number | null
          description: string
          pregnancy: string
          sex: string
        }
        rule_id: string
        source_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        synthetic: boolean
        test_id: string
        unit: string
        version: number
      }
      kind: string
      record_id: string
      rule_id: string
      version: number
    }>
    rule_versions: Array<{
      checksum: string
      rule_id: string
      version: number
    }>
    status: string
  }
  "GET /api/v1/labs/observations/{obs_id}/interpretations": {
    interpretations: Array<{
      basis: string
      calculated_at: string
      engine_version: string
      evidence_chunk_ids: Array<unknown>
      inputs: {
        canonical_unit: string
        canonical_value: string
        comparator: null
        loinc: string
        printed_flag: string
        printed_flag_text: string
        reference_range_text: string
        sample_date: string
        test_id: string
        test_name: string
        unit: string
        value: string
      }
      interpretation_id: string
      limitations: Array<{
        code: string
        text: string
      }>
      observation_id: string
      population_used: null | {
        age_years: null
        pregnancy: null
        sex: null
      }
      range_used: {
        high: string
        high_inclusive: boolean
        low: string
        low_inclusive: boolean
      }
      refused_rule_codes: Array<unknown>
      report_id: string
      result: {
        basis: string
        clinical_rules: {
          borderline: {
            status: string
          }
          critical_value: {
            message: string
            status: string
          }
          rules: Array<{
            approval_date: string
            approver_name: string
            checksum: string
            effective_date: string
            kind: string
            label: string
            limitations: Array<string>
            outcome: string
            population: string
            reason: null
            rule_id: string
            source_references: Array<{
              organization: string
              publication_date: null
              section: null
              title: string
              url: null
              version: null
            }>
            unit_used: string
            value_used: string
            version: number
          }>
        }
        engine_version: string
        lab_printed_flag: {
          flag: string
          printed_critical: boolean
          text: string
        }
        limitations: Array<{
          code: string
          text: string
        }>
        reference_comparison: {
          basis: string
          comparator: null
          explanation: string
          range_text: string
          range_unit: string
          range_unit_assumed: boolean
          range_used: {
            high: string
            high_inclusive: boolean
            low: string
            low_inclusive: boolean
          }
          reason: null
          state: string
          unit: string
          value_used: string
        }
        result_state: string
      }
      result_state: string
      rule_snapshots: Array<{
        approval_date: string
        approver_name: string
        checksum: string
        config: {
          bands: Array<unknown>
          critical_high: string
          critical_high_inclusive: boolean
          critical_low: null
          critical_low_inclusive: boolean
          effective_date: string
          kind: string
          limitations: Array<string>
          method: null
          notes: null
          population: {
            age_max_years: null
            age_min_years: null
            description: string
            pregnancy: string
            sex: string
          }
          rule_id: string
          source_references: Array<{
            organization: string
            publication_date: null
            section: null
            title: string
            url: null
            version: null
          }>
          synthetic: boolean
          test_id: string
          unit: string
          version: number
        }
        kind: string
        record_id: string
        rule_id: string
        version: number
      }>
      rule_versions: Array<{
        checksum: string
        rule_id: string
        version: number
      }>
      status: string
    }>
  }
  "GET /api/v1/labs/observations/{obs_id}/interpretations/{interp_id}/reproduce": {
    engine_version_now: string
    engine_version_stored: string
    identical: boolean
    interpretation_id: string
  }
  "POST /api/v1/labs/reports": {
    notices: Array<string>
    report: {
      blocking_warnings: Array<unknown>
      confirmed_at: null
      content_type: string
      created_at: string
      document: null
      error_code: null
      error_message: null
      id: string
      lab_name: null
      metadata: {
        confirmed: null
        corrections: Record<string, never>
        effective: Record<string, never>
        extracted: null
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: null
      sample_date: null
      size_bytes: number
      stats: null
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<unknown>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<unknown>
    }
  } | {
    notices: Array<string>
    report: {
      blocking_warnings: Array<string>
      confirmed_at: null
      content_type: string
      created_at: string
      document: null | {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<string>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null | string
      error_message: null | string
      id: string
      lab_name: null | string
      metadata: {
        confirmed: null
        corrections: Record<string, never>
        effective: {
          lab_name?: string
          patient_age?: number
          patient_name?: string
          patient_names_differ?: boolean
          patient_sex?: string
          sample_date?: string
          sample_date_assumed_day_first?: boolean
          sample_date_text?: string
        }
        extracted: null | {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: null | string
      size_bytes: number
      stats: null | {
        document_class?: string
        elapsed_seconds?: number
        engine?: null | string
        extractor_version: string
        lines: number
        mean_ocr_confidence: null | number
        needs_review?: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines?: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "GET /api/v1/labs/reports": {
    page?: number
    page_size?: number
    per_page?: number
    reports: Array<{
      confirmed_at: null | string
      content_type: string
      created_at: string
      error_code: null
      error_message: null
      id: string
      lab_name: string
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      same_file: null | {
        copies: number
        counted_report_id: string
      }
      sample_date: string
      size_bytes: number
      status: string
    }>
    total?: number
  }
  "GET /api/v1/labs/reports/{report_id}": {
    report: {
      blocking_warnings: Array<string>
      confirmed_at: null | string
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: null | string
      metadata: {
        confirmed: null | {
          lab_name: string
          sample_date: string
        }
        corrections: {
          sample_date?: string
        }
        effective: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
        extracted: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      same_file: null | {
        copies: number
        counted_report_id: string
      }
      sample_date: null | string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "DELETE /api/v1/labs/reports/{report_id}": {
    deleted: boolean
    id: string
  }
  "POST /api/v1/labs/reports/{report_id}/cancel": {
    processing: {
      attempt: number
      can_cancel: boolean
      can_retry: boolean
      cancel_requested: boolean
      finished_at: string
      job_status: string
      max_attempts: number
      queued_at: string
      started_at: null
    }
    report: {
      confirmed_at: null
      content_type: string
      created_at: string
      error_code: string
      error_message: string
      id: string
      lab_name: null
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: null
      sample_date: null
      size_bytes: number
      status: string
    }
    state: string
  } | {
    processing: {
      attempt: number
      can_cancel: boolean
      can_retry: boolean
      cancel_requested: boolean
      finished_at: null
      job_status: string
      max_attempts: number
      queued_at: string
      started_at: string
    }
    report: {
      confirmed_at: null
      content_type: string
      created_at: string
      error_code: null
      error_message: null
      id: string
      lab_name: null
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: null
      sample_date: null
      size_bytes: number
      status: string
    }
    state: string
  }
  "GET /api/v1/labs/reports/{report_id}/cards": {
    cards: Array<{
      basis: string
      calculated_at: string
      clinical_review_status: {
        comparison: string
        education: string
        rules: string
      }
      clinical_rules_applied: Array<unknown>
      comparator: null
      confirmed_value: string
      critical_screening: {
        message: string
        status: string
      }
      deterministic_comparison: {
        basis: string
        comparator: null
        explanation: string
        range_text: string
        range_unit: string
        range_unit_assumed: boolean
        range_used: {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
        }
        reason: null
        state: string
        unit: string
        value_used: string
      }
      education: {
        citations: Array<unknown>
        message: string
        reason: string
        sentences: Array<unknown>
        status: string
      }
      engine_version: string
      history: Array<{
        change_from_previous: null
        comparator: null
        compatibility: null | string
        excluded_reason: null | string
        observation_id: string
        plot_value: null | string
        plotted: boolean
        range_comparison: string
        range_in_other_unit: boolean
        range_used: {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
        }
        report_id: string
        reported_range: string
        sample_date: string
        transformation: null
        unit_as_reported: string
        value_as_reported: string
      }>
      interpretation_id: string
      limitations: Array<{
        code: string
        text: string
      }>
      observation_id: string
      printed_flag: {
        flag: null | string
        printed_critical: boolean
        text: null | string
      }
      reported_range: string
      result_state: string
      sample_date: string
      test: {
        catalogue_name: string
        loinc: null | string
        name_on_report: string
        test_id: string
      }
      unit: string
    }>
    report_id: string
  }
  "POST /api/v1/labs/reports/{report_id}/confirm": {
    observations: Array<{
      blocking_warnings: Array<string>
      confidence: number
      confirmed: null | {
        canonical_unit: null | string
        canonical_value: null | string
        comparator: null | string
        loinc: null | string
        printed_flag: null | string
        reference_range_text: null | string
        sample_date: string
        scorable: boolean
        test_id: null | string
        test_name: string
        unit: string
        value: string
      }
      corrections: {
        printed_name?: null | string
        reference_range?: null | string
        test_id?: null | string
        unit?: string
        value?: string
        verified_fields?: Array<string>
      }
      effective: {
        canonical_reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        canonical_unit: null | string
        canonical_value: null | string
        comparator: null | string
        conversion_basis: null | string
        loinc: null | string
        mapping_confidence: number
        mapping_method: string
        printed_flag: null | string
        reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        test_id: null | string
        test_name: null | string
        unit: string
        value: null | string
      }
      id: string
      position: number
      provenance: {
        association: string
        bbox: Array<number>
        cells: {
          flag?: {
            bbox: Array<number>
            text: string
          }
          name?: {
            bbox: Array<number>
            text: string
          }
          range?: {
            bbox: Array<number>
            text: string
          }
          result?: {
            bbox: Array<number>
            text: string
          }
          unit?: {
            bbox: Array<number>
            text: string
          }
        }
        confidence: {
          calibrated: boolean
          components: {
            identity?: number
            numeric?: number
            reference_interval?: number
            table_association?: number
            text_recognition?: number
            unit?: number
          }
        }
        coordinate_space: string
        engine: null | string
        identity: null | {
          class: string
          method_qualifier?: null
          reason: string
          test_id: null | string
        }
        method: null | {
          source: string
          text: null
        }
        open_required_fields: Array<unknown>
        open_uncertain_fields: Array<string>
        page: number
        page_size: Array<number>
        quarantined: boolean
        range_structure: null | {
          high_inclusive?: boolean
          labelled?: boolean
          low_inclusive?: boolean
          structure: string
          usable_for_comparison: boolean
        }
        required_fields: Array<string>
        route: string
        specimen: null | {
          source: string
          text: null
        }
        uncertain_fields: Array<string>
        verified_fields: Array<string>
      }
      raw: {
        flag_text: null | string
        line_confidence: number
        page: number
        printed_name: string
        reference_range_text: null | string
        source: string
        source_text: string
        unit_text: string
        value_text: string
      }
      scorable: boolean
      source_page: number
      status: string
      unsure_fields: Array<string>
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }>
    report: {
      blocking_warnings: Array<unknown>
      confirmed_at: string
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: null | string
      metadata: {
        confirmed: {
          lab_name: null | string
          sample_date: string
        }
        corrections: {
          sample_date?: string
        }
        effective: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
        extracted: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null | string
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "PATCH /api/v1/labs/reports/{report_id}/metadata": {
    report: {
      blocking_warnings: Array<unknown>
      confirmed_at: null
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: string
      metadata: {
        confirmed: null
        corrections: {
          lab_name?: string
          sample_date?: string
        }
        effective: {
          lab_name: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
        extracted: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null | string
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "GET /api/v1/labs/reports/{report_id}/observations": {
    observations: Array<{
      blocking_warnings: Array<string>
      confidence: number
      confirmed: null | {
        canonical_unit: string
        canonical_value: string
        comparator: null
        loinc: null | string
        printed_flag: null | string
        reference_range_text: string
        sample_date: string
        scorable: boolean
        test_id: string
        test_name: string
        unit: string
        value: string
      }
      corrections: {
        printed_name?: null | string
        reference_range?: null | string
        test_id?: null | string
        unit?: string
        value?: string
        verified_fields?: Array<string>
      }
      effective: {
        canonical_reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        canonical_unit: null | string
        canonical_value: null | string
        comparator: null | string
        conversion_basis: null | string
        loinc: null | string
        mapping_confidence: number
        mapping_method: string
        printed_flag: null | string
        reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        test_id: null | string
        test_name: null | string
        unit: string
        value: null | string
      }
      id: string
      position: number
      provenance: null | {
        association: string
        bbox: Array<number>
        cells: {
          flag?: {
            bbox: Array<number>
            text: string
          }
          name?: {
            bbox: Array<number>
            text: string
          }
          range?: {
            bbox: Array<number>
            text: string
          }
          result?: {
            bbox: Array<number>
            text: string
          }
          unit?: {
            bbox: Array<number>
            text: string
          }
        }
        confidence: {
          calibrated: boolean
          components: {
            identity?: number
            numeric?: number
            reference_interval?: number
            table_association?: number
            text_recognition?: number
            unit?: number
          }
        }
        coordinate_space: string
        engine: null | string
        identity: null | {
          class: string
          method_qualifier?: null
          reason: string
          test_id: null | string
        }
        method: null | {
          source: string
          text: null
        }
        open_required_fields: Array<string>
        open_uncertain_fields: Array<string>
        page: number
        page_size: Array<number>
        quarantined: boolean
        range_structure: null | {
          high_inclusive?: boolean
          labelled?: boolean
          low_inclusive?: boolean
          structure: string
          usable_for_comparison: boolean
        }
        required_fields: Array<string>
        route: string
        specimen: null | {
          source: string
          text: null | string
        }
        uncertain_fields: Array<string>
        verified_fields: Array<string>
      }
      raw: {
        flag_text: null | string
        line_confidence: number
        page: number
        printed_name: string
        reference_range_text: null | string
        source: string
        source_text: string
        unit_text: string
        value_text: string
      }
      scorable: boolean
      source_page: number
      status: string
      unsure_fields: Array<string>
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }>
    report_id: string
    status: string
  }
  "POST /api/v1/labs/reports/{report_id}/observations": {
    observation: {
      blocking_warnings: Array<string>
      confidence: number
      confirmed: null
      corrections: {
        printed_name?: null | string
        reference_range?: null | string
        test_id?: null | string
        unit?: null | string
        value?: null | string
      }
      effective: {
        canonical_reference_range: null
        canonical_unit: null | string
        canonical_value: null | string
        comparator: null
        conversion_basis: null | string
        loinc: null | string
        mapping_confidence: number
        mapping_method: string
        printed_flag: null
        reference_range: null
        test_id: null | string
        test_name: null | string
        unit: string
        value: null | string
      }
      id: string
      position: number
      provenance: null | {
        association: string
        bbox: Array<number>
        cells: Record<string, never>
        confidence: {
          calibrated: boolean
          components: Record<string, never>
        }
        coordinate_space: string
        engine: null
        identity: null
        method: null
        open_required_fields: Array<unknown>
        open_uncertain_fields: Array<unknown>
        page: number
        page_size: Array<number>
        quarantined: boolean
        range_structure: null
        required_fields: Array<unknown>
        route: string
        specimen: null
        uncertain_fields: Array<unknown>
        verified_fields: Array<unknown>
      }
      raw: {
        flag_text: null
        line_confidence: number
        page: number
        printed_name: string
        reference_range_text: null
        source: string
        source_text: string
        unit_text: string
        value_text: string
      }
      scorable: boolean
      source_page: number
      status: string
      unsure_fields: Array<string>
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
    report: {
      blocking_warnings: Array<string>
      confirmed_at: null
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: null
      metadata: {
        confirmed: null
        corrections: Record<string, never>
        effective: {
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date: string
          sample_date_assumed_day_first: boolean
          sample_date_text: string
        }
        extracted: {
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date: string
          sample_date_assumed_day_first: boolean
          sample_date_text: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null | string
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "PATCH /api/v1/labs/reports/{report_id}/observations/{obs_id}": {
    observation: {
      blocking_warnings: Array<string>
      confidence: number
      confirmed: null
      corrections: {
        printed_name?: null | string
        reference_range?: null | string
        test_id?: null | string
        unit?: string
        value?: string
        verified_fields?: Array<string>
      }
      effective: {
        canonical_reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        canonical_unit: null | string
        canonical_value: null | string
        comparator: null | string
        conversion_basis: null | string
        loinc: null | string
        mapping_confidence: number
        mapping_method: string
        printed_flag: null | string
        reference_range: null | {
          high: null | string
          high_inclusive: boolean
          low: null | string
          low_inclusive: boolean
          text: string
        }
        test_id: null | string
        test_name: null | string
        unit: string
        value: null | string
      }
      id: string
      position: number
      provenance: {
        association: string
        bbox: Array<number>
        cells: {
          flag?: {
            bbox: Array<number>
            text: string
          }
          name: {
            bbox: Array<number>
            text: string
          }
          range?: {
            bbox: Array<number>
            text: string
          }
          result?: {
            bbox: Array<number>
            text: string
          }
          unit?: {
            bbox: Array<number>
            text: string
          }
        }
        confidence: {
          calibrated: boolean
          components: {
            identity: number
            numeric: number
            reference_interval: number
            table_association: number
            text_recognition: number
            unit: number
          }
        }
        coordinate_space: string
        engine: string
        identity: {
          class: string
          method_qualifier?: null
          reason: string
          test_id: null | string
        }
        method: {
          source: string
          text: null
        }
        open_required_fields: Array<unknown>
        open_uncertain_fields: Array<string>
        page: number
        page_size: Array<number>
        quarantined: boolean
        range_structure: {
          high_inclusive?: boolean
          labelled?: boolean
          low_inclusive?: boolean
          structure: string
          usable_for_comparison: boolean
        }
        required_fields: Array<string>
        route: string
        specimen: {
          source: string
          text: null
        }
        uncertain_fields: Array<string>
        verified_fields: Array<string>
      }
      raw: {
        flag_text: null | string
        line_confidence: number
        page: number
        printed_name: string
        reference_range_text: string
        source: string
        source_text: string
        unit_text: string
        value_text: string
      }
      scorable: boolean
      source_page: number
      status: string
      unsure_fields: Array<string>
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
    report: {
      blocking_warnings: Array<string>
      confirmed_at: null
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: null | string
      metadata: {
        confirmed: null
        corrections: {
          sample_date?: string
        }
        effective: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
        extracted: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: null | string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null | string
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "POST /api/v1/labs/reports/{report_id}/retry": {
    processing: {
      attempt: number
      can_cancel: boolean
      can_retry: boolean
      cancel_requested: boolean
      finished_at: null
      job_status: string
      max_attempts: number
      queued_at: string
      started_at: null
    }
    report: {
      blocking_warnings: Array<unknown>
      confirmed_at: null
      content_type: string
      created_at: string
      document: null
      error_code: null
      error_message: null
      id: string
      lab_name: null
      metadata: {
        confirmed: null
        corrections: Record<string, never>
        effective: Record<string, never>
        extracted: null
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: null | string
      sample_date: null
      size_bytes: number
      stats: null
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<unknown>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<unknown>
    }
  }
  "GET /api/v1/labs/reports/{report_id}/revisions": {
    report_id: string
    revisions: Array<{
      changes: {
        added?: {
          from: null
          to: {
            printed_name: string
            reference_range: null
            unit: string
            value: string
          }
        }
        sample_date?: {
          from: string
          to: string
        }
        unit?: {
          from: string
          to: string
        }
        unread_lines?: {
          from: null
          to: {
            not_a_result: Array<string>
          }
        }
        value?: {
          from: string
          to: string
        }
        verified_fields?: {
          from: Array<unknown>
          to: Array<string>
        }
      }
      created_at: string
      kind: string
      observation_id: null | string
      reason: null | string
      sequence: number
    }>
  }
  "GET /api/v1/labs/reports/{report_id}/status": {
    error_code: null | string
    error_message: null | string
    id: string
    processing: {
      attempt: number
      can_cancel: boolean
      can_retry: boolean
      cancel_requested: boolean
      finished_at: null | string
      job_status: string
      max_attempts: number
      queued_at: string
      started_at: null | string
    }
    status: string
  }
  "GET /api/v1/labs/reports/{report_id}/summary": {
    comparison_unavailable: Array<{
      name: string
      observation_id: string
      reason: string
      text: string
    }>
    data_quality: {
      needs_review: Array<string>
      note: string
      readiness_version: string
    }
    discussion_points: Array<{
      kind: string
      observation_id: string
      text: string
    }>
    distribution: Array<{
      count: number
      key: string
      label: string
    }>
    lab_critical: Array<string>
    lab_flagged: Array<string>
    method: string
    missing_information: Array<{
      field: string
      observation_id: string
      text: string
    }>
    notice: string
    observations: Array<{
      comparator: null | string
      comparison: string
      comparison_reason: null | string
      data_quality: {
        reasons: Array<string>
        status: string
      }
      lab_critical: boolean
      limitations: Array<{
        code: string
        text: string
      }>
      name: string
      name_on_report: string
      observation_id: string
      previous_compatible: {
        change: null | {
          assessment: null
          delta: string
          percent: {
            reason: null | string
            value: null | string
          }
          unit: string
        }
        current_plot_value?: string
        previous: null | {
          observation_id: string
          report_id: string
          reported_range: string
          sample_date: string
          unit: string
          unit_as_reported: string
          value: string
          value_as_reported: string
        }
        reason: null | string
        status: string
      }
      printed_flag: null | string
      printed_flag_text: null | string
      range_used: null | {
        high: null | string
        high_inclusive: boolean
        low: null | string
        low_inclusive: boolean
      }
      reported_range: null | string
      sample_date: string
      test_id: string
      unit: string
      value: string
    }>
    outside_range: Array<string>
    repeated_tests: Array<unknown>
    report: {
      confirmed_at: string
      created_at: string
      id: string
      lab_name: string
      sample_date: string
      source: string
      status: string
    }
    summary_version: string
    totals: {
      above: number
      below: number
      compared: number
      observations: number
      outside_expected: number
      unavailable: number
      within: number
    }
  }
  "POST /api/v1/labs/reports/{report_id}/unread-lines": {
    report: {
      blocking_warnings: Array<string>
      confirmed_at: null
      content_type: string
      created_at: string
      document: {
        class: string
        collection_time: {
          source: string
          text: null | string
        }
        coordinate_space: string
        fasting: {
          source: string
          text: null
        }
        page_findings: Array<unknown>
        pages: Array<{
          page: number
          preprocessing: Array<unknown>
          quality_issues: Array<unknown>
          quality_messages: Array<unknown>
          retake_recommended: boolean
          route: string
          size: Array<number>
        }>
        quarantined_pages: Array<unknown>
        version: string
      }
      error_code: null
      error_message: null
      id: string
      lab_name: null | string
      metadata: {
        confirmed: null
        corrections: {
          sample_date?: string
        }
        effective: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
        extracted: {
          lab_name?: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date?: string
          sample_date_assumed_day_first: boolean
          sample_date_text?: string
        }
      }
      observation_count: number
      original_filename: string
      page_count: number
      processed_at: string
      sample_date: null | string
      size_bytes: number
      stats: {
        document_class: string
        elapsed_seconds: number
        engine: null
        extractor_version: string
        lines: number
        mean_ocr_confidence: null
        needs_review: number
        observations: number
        ocr_pages: number
        pages: number
        table_rows: number
        text_pages: number
        unread_lines: number
      }
      status: string
      unread_lines: {
        checked: boolean
        lines: Array<{
          bbox: Array<number>
          decision: null | string
          id: string
          page: number
          reason: string
          text: string
        }>
        not_shown: number
        open: number
        pictures: Array<unknown>
        total: number
      }
      warnings: Array<{
        blocking: boolean
        code: string
        message: string
      }>
    }
  }
  "GET /api/v1/labs/trends": {
    notice: string
    tests: Array<{
      comparable: number
      results: number
      test_id: string
      test_name: string
    }>
  }
  "GET /api/v1/labs/trends/{test_id}": {
    compatibility_version: string
    excluded_count: number
    notice: string
    order: string
    plot_unit: null | string
    plotted_count: number
    points: Array<{
      change_from_previous: null | {
        assessment: null
        delta: string
        percent: {
          reason: null
          value: string
        }
        unit: string
      }
      comparator: null | string
      compatibility: null | string
      excluded_reason: null | string
      observation_id: string
      plot_value: null | string
      plotted: boolean
      range_comparison: string
      range_in_other_unit: boolean
      range_used: {
        high: string
        high_inclusive: boolean
        low: null | string
        low_inclusive: boolean
      }
      report_id: string
      reported_range: string
      sample_date: string
      transformation: null
      unit_as_reported: string
      value_as_reported: string
    }>
    test_id: string
    test_name: string
    trend_assessment: null
    trend_assessment_status: string
  }
  "GET /api/v1/me/audit-events": {
    events: Array<{
      action: string
      occurred_at: string
      outcome: string
      target_type: null | string
    }>
  }
  "GET /api/v1/me/consents": {
    history: Array<{
      granted_at: string
      id: string
      notice_version: string
      purpose: string
      status: string
      withdrawal_reason: null | string
      withdrawn_at: null | string
    }>
    status: {
      care_planning: {
        current_notice_version: string
        granted: boolean
      }
      conversation_memory: {
        current_notice_version: string
        granted: boolean
      }
      employer_wellness_sharing: {
        current_notice_version: string
        granted: boolean
      }
      health_data_storage: {
        current_notice_version: string
        granted: boolean
      }
      health_tracking: {
        current_notice_version: string
        granted: boolean
      }
      lab_report_processing: {
        current_notice_version: string
        granted: boolean
      }
      medical_history_storage: {
        current_notice_version: string
        granted: boolean
      }
      personalized_ai: {
        current_notice_version: string
        granted: boolean
      }
      third_party_ai_processing: {
        current_notice_version: string
        granted: boolean
      }
    }
  }
  "POST /api/v1/me/consents": {
    consent: {
      granted_at: string
      id: string
      notice_version: string
      purpose: string
      status: string
      withdrawal_reason: null
      withdrawn_at: null
    }
  }
  "GET /api/v1/me/consents/{consent_id}": {
    consent: {
      granted_at: string
      id: string
      notice_version: string
      purpose: string
      status: string
      withdrawal_reason: null
      withdrawn_at: null
    }
  }
  "POST /api/v1/me/consents/{purpose}/withdraw": {
    erased: {
      care_items?: number
      dq_review_decisions?: number
      dq_review_items?: number
      health_calculations?: number
      health_family_history?: number
      health_goals?: number
      health_history_entries?: number
      health_lifestyle_records?: number
      health_observations?: number
      health_profile?: number
      lab_extraction_jobs?: number
      lab_files?: number
      lab_interpretations?: number
      lab_observations?: number
      lab_reports?: number
      lab_revisions?: number
      program_activity_records?: number
      program_enrollment_evidence_invalidated?: number
      program_enrollments?: number
      program_evaluations?: number
      risk_evaluations?: number
      vita_conversations?: number
      vital_score_snapshots?: number
    }
    withdrawn_purposes: Array<string>
  }
  "GET /api/v1/me/deletion-requests": {
    deletion_requests: Array<{
      completed_at: null | string
      id: string
      requested_at: string
      scheduled_for: string
      scope: string
      status: string
    }>
  }
  "POST /api/v1/me/deletion-requests": {
    deletion_request: {
      completed_at: null | string
      id: string
      requested_at: string
      scheduled_for: string
      scope: string
      status: string
    }
  }
  "GET /api/v1/me/deletion-requests/{request_id}": {
    deletion_request: {
      completed_at: null
      id: string
      requested_at: string
      scheduled_for: string
      scope: string
      status: string
    }
  }
  "POST /api/v1/me/deletion-requests/{request_id}/cancel": {
    deletion_request: {
      completed_at: null
      id: string
      requested_at: string
      scheduled_for: string
      scope: string
      status: string
    }
  }
  "POST /api/v1/me/export": {
    account: {
      created_at: string
      email: string
      id: string
    }
    account_events: Array<{
      action: string
      at: string
      outcome: string
    }>
    computed_by_the_service: {
      health_calculations: Array<unknown>
      lab_extraction_jobs: Array<{
        created_at: string
        extractor_version: string
        finished_at: string
        id: string
        report_id: string
        status: string
      }>
      lab_interpretations: Array<{
        calculated_at: string
        engine_version: string
        id: string
        observation_id: string
        report_id: string
        status: string
      }>
      program_evaluations: Array<unknown>
      risk_evaluations: Array<unknown>
      vital_score_snapshots: Array<unknown>
    }
    export_version: string
    made_at: string
    notes: Array<string>
    original_files: Array<{
      address: string
      file_name: string
      report_id: string
    }>
    records: {
      care_items: Array<unknown>
      consent_records: Array<{
        granted_at: string
        id: string
        notice_version: string
        purpose: string
        status: string
        withdrawal_reason: null
        withdrawn_at: null
      }>
      data_deletion_requests: Array<unknown>
      dq_review_decisions: Array<{
        created_at: string
        decision: string
        id: string
        item_id: string
        reason: string
        record: {
          kept: null
          observation_ids: Array<string>
        }
        sequence: number
      }>
      dq_review_items: Array<{
        created_at: string
        fingerprint: string
        id: string
        kind: string
        record: {
          default_kept_observation_id?: string
          detector: string
          observation_ids: Array<string>
          reasons: Array<string>
          report_ids: Array<string>
        }
        resolved_at: string
        status: string
      }>
      health_family_history: Array<unknown>
      health_goal_checkins: Array<unknown>
      health_goals: Array<unknown>
      health_history_entries: Array<unknown>
      health_lifestyle_records: Array<unknown>
      health_observations: Array<{
        confirmation: string
        created_at: string
        id: string
        kind: string
        measured_at: string
        record: {
          catalogue_version: string
          components: {
            diastolic: {
              unit: string
              value: string
            }
            systolic: {
              unit: string
              value: string
            }
          }
          context: {
            arm: string
            position: string
            rested_minutes: number
            setting: string
          }
          entered: {
            diastolic: {
              unit: string
              value: string
            }
            systolic: {
              unit: string
              value: string
            }
          }
          kind: string
          method: string
          note: null
        }
        source_kind: string
        status: string
        supersedes_id: null
      }>
      health_provenance_events: Array<{
        action: string
        at: string
        channel: string
        details: null
        id: string
        observation_id: string
      }>
      incident_reports: Array<{
        application?: string
        capability_id: null
        category: string
        created_at: string
        description: string
        id: string
        reported_severity: string
        status: string
        updated_at: string
      }>
      lab_amendments: Array<{
        created_at: string
        id: string
        observation_id: string
        reason: string
        record: {
          after: {
            canonical_unit: string
            canonical_value: string
            comparator: null
            loinc: string
            printed_flag: string
            reference_range_text: string
            sample_date: string
            scorable: boolean
            test_id: string
            test_name: string
            unit: string
            value: string
          }
          before: {
            canonical_unit: string
            canonical_value: string
            comparator: null
            loinc: string
            printed_flag: string
            reference_range_text: string
            sample_date: string
            scorable: boolean
            test_id: string
            test_name: string
            unit: string
            value: string
          }
          changes: {
            value: {
              from: string
              to: string
            }
          }
          fields: Array<string>
          invalidated: {
            lab_interpretations: Array<unknown>
            program_evaluations: Array<unknown>
            risk_evaluations: Array<unknown>
            vital_score_snapshots: Array<unknown>
          }
          service_version: string
        }
        report_id: string
        sequence: number
      }>
      lab_observations: Array<{
        confidence: number
        confirmed: {
          canonical_unit: string
          canonical_value: string
          comparator: null
          loinc: null | string
          printed_flag: null | string
          reference_range_text: string
          sample_date: string
          scorable: boolean
          test_id: string
          test_name: string
          unit: string
          value: string
        }
        confirmed_at: string
        created_at: string
        evidence: {
          association: string
          bbox: Array<number>
          calibrated: boolean
          cells: {
            flag?: {
              bbox: Array<number>
              text: string
            }
            name: {
              bbox: Array<number>
              text: string
            }
            range: {
              bbox: Array<number>
              text: string
            }
            result: {
              bbox: Array<number>
              text: string
            }
            unit: {
              bbox: Array<number>
              text: string
            }
          }
          components: {
            identity: number
            numeric: number
            reference_interval: number
            table_association: number
            text_recognition: number
            unit: number
          }
          coordinate_space: string
          engine: string
          engine_version: string
          extracted_at: string
          field_warnings: Record<string, never>
          identity: {
            class: string
            method_qualifier?: null
            reason: string
            test_id: string
          }
          method: {
            source: string
            text: null
          }
          needs_review: boolean
          page: number
          page_size: Array<number>
          preprocess: null
          range_structure: {
            high_inclusive: boolean
            labelled: boolean
            low_inclusive: boolean
            structure: string
            usable_for_comparison: boolean
          }
          required_fields: Array<unknown>
          route: string
          row_issues: Array<unknown>
          section: null
          specimen: {
            source: string
            text: null
          }
          thresholds_calibrated_for_engine: boolean
          uncertain_fields: Array<string>
          unit_hint: null
          version: string
        }
        id: string
        normalized: {
          canonical_reference_range: {
            high: null | string
            high_inclusive: boolean
            low: null | string
            low_inclusive: boolean
            text: string
          }
          canonical_unit: string
          canonical_value: string
          comparator: null
          conversion_basis: null
          loinc: null | string
          mapping_confidence: number
          mapping_method: string
          printed_flag: null | string
          reference_range: {
            high: null | string
            high_inclusive: boolean
            low: null | string
            low_inclusive: boolean
            text: string
          }
          test_id: string
          test_name: string
          unit: string
          value: string
        }
        position: number
        raw: {
          flag_text: null | string
          line_confidence: number
          page: number
          printed_name: string
          reference_range_text: string
          source: string
          source_text: string
          unit_text: string
          value_text: string
        }
        report_id: string
        scorable: boolean
        source_page: number
        status: string
        updated_at: string
        user_values: null | {
          verified_fields: Array<string>
        }
        warnings: Array<string>
      }>
      lab_reports: Array<{
        analysis: {
          collection_time: {
            source: string
            text: null
          }
          coordinate_space: string
          document: {
            class: string
            pdf_kind: string
          }
          elapsed_seconds: number
          engine: null
          engine_version: null
          fasting: {
            source: string
            text: null
          }
          page_analysis: {
            findings: Array<unknown>
            missing_printed_pages: Array<unknown>
            page_count: number
            pages: Array<{
              page: number
              patient_fingerprint: string
              sample_date: string
              sample_date_text_present: boolean
            }>
            quarantined_pages: Array<unknown>
          }
          pages: Record<string, {
            route: string
            size: Array<number>
          }>
          quality_issues: Array<unknown>
          report_warnings: Array<unknown>
          unread_lines: {
            lines: Array<unknown>
            pictures: Array<unknown>
            total: number
            version: string
          }
          version: string
        }
        confirmed_at: string
        content_type: string
        created_at: string
        deleted_at: null
        error_code: null
        extractor_version: string
        file_kind: string
        id: string
        metadata_confirmed: {
          lab_name: string
          sample_date: string
        }
        metadata_raw: {
          lab_name: string
          patient_age: number
          patient_name: string
          patient_names_differ: boolean
          patient_sex: string
          sample_date: string
          sample_date_assumed_day_first: boolean
          sample_date_text: string
        }
        metadata_user: {
          sample_date: string
        }
        original_filename: string
        page_count: number
        processed_at: string
        size_bytes: number
        stats: {
          document_class: string
          elapsed_seconds: number
          engine: null
          extractor_version: string
          lines: number
          mean_ocr_confidence: null
          needs_review: number
          observations: number
          ocr_pages: number
          pages: number
          table_rows: number
          text_pages: number
          unread_lines: number
        }
        status: string
        updated_at: string
        warnings: Array<unknown>
      }>
      lab_revisions: Array<{
        changes: {
          sample_date?: {
            from: string
            to: string
          }
          verified_fields?: {
            from: Array<unknown>
            to: Array<string>
          }
        }
        created_at: string
        id: string
        kind: string
        observation_id: null | string
        reason: null
        report_id: string
        sequence: number
      }>
      pilot_participants: Array<{
        consent_version: string
        criteria_version: string
        ended_at: string
        ended_by: string
        enrolled_at: string
        status: string
        study_number: string
      }>
      program_activity_records: Array<unknown>
      program_enrollments: Array<unknown>
      reviewer_credentials: Array<unknown>
      user_profiles: Array<unknown>
      user_roles: Array<{
        granted_at: string
        role_id: number
      }>
      vita_conversations: Array<{
        created_at: string
        expires_at: string
        id: string
        title: string
        updated_at: string
      }>
      vita_messages: Array<{
        content: {
          open_it_at?: string
          response?: {
            answer_state?: null | string
            assistant: {
              mode: string
              reason: string
            }
            blocks: Array<{
              group?: string
              items?: Array<{
                comparator: null
                date: string
                label: string
                limitations: Array<string>
                printed_flag_text: null | string
                reference_range_text: string
                report_id: string
                source: string
                test_id: string
                unit: string
                value: string
                verification_status: string
              }>
              link?: string
              text?: string
              title?: string
              tone?: string
              type: string
            }>
            citations: Array<unknown>
            conversation: {
              created_at: string
              expires_at: string
              id: string
              title: string
              updated_at: string
            }
            disclaimer: string
            generation: {
              mode: string
            }
            mode: string
            personal_context_used: boolean
            records_used: Array<{
              count: number
              group: string
              label: string
              latest_date: string
              link: string
            }>
            status: string
            stored: boolean
            tools_used: Array<unknown>
          }
          text?: string
          withheld?: string
        }
        conversation_id: string
        created_at: string
        id: string
        role: string
      }>
    }
  }
  "GET /api/v1/me/home": {
    care: {
      body: unknown
      status: number
    }
    consents: {
      body: unknown
      status: number
    }
    data_quality: {
      body: unknown
      status: number
    }
    enrollments: {
      body: unknown
      status: number
    }
    goals: {
      body: unknown
      status: number
    }
    latest_report: null | {
      body: unknown
      report_id: string
      status: number
    }
    program_readiness: {
      body: unknown
      status: number
    }
    reports: {
      body: unknown
      status: number
    }
    risk_readiness: {
      body: unknown
      status: number
    }
    score_readiness: {
      body: unknown
      status: number
    }
    vita: {
      body: unknown
      status: number
    }
    vitals: {
      body: unknown
      status: number
    }
  }
  "GET /api/v1/me/profile": {
    profile: {
      age_status?: string
      age_status_text?: null | string
      display_name: null | string
      health: null | {
        age?: number
        age_recorded_on?: string
        allergies?: Array<string>
      }
      language: null
      updated_at?: string
    }
  }
  "PUT /api/v1/me/profile": {
    profile: {
      age_status: string
      age_status_text: null | string
      display_name: null | string
      health: null | {
        age?: number
        age_recorded_on?: string
        allergies?: Array<string>
        conditions?: Array<string>
        medications?: Array<string>
        sex?: string
      }
      language: null | string
      updated_at: string
    }
  }
  "DELETE /api/v1/me/profile": {
    profile: {
      display_name: null
      health: null
      language: null
    }
  }
  "GET /api/v1/me/trends": {
    list: {
      status: number
      body: unknown
    }
    labs: Record<string, {
      status: number
      body: unknown
    }>
    vitals: Record<string, {
      status: number
      body: unknown
    }>
  }
  "POST /api/v1/pilot/enrolment": {
    participation: string
    study_number: string
  }
  "GET /api/v1/pilot/status": {
    contact?: null | string
    eligibility: null
    mode: string
    participation: null | string
    record?: {
      consent_version: string
      criteria_version: string
      ended_at: null | string
      ended_by: null | string
      enrolled_at: string
    }
    study_number: null | string
  }
  "POST /api/v1/pilot/withdrawal": {
    message: string
    participation: string
  }
  "GET /api/v1/programs": {
    categories: {
      diabetes_prevention: string
      heart_health: string
      nutrition_improvement: string
      vitamin_deficiency_education: string
      weight_management: string
    }
    demonstration: boolean
    demonstration_label: null | string
    message?: string
    mode: null | string
    note: string
    personalized?: boolean
    programs: Array<{
      activities: Array<{
        activity_id: string
        content_sources: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description: string
        interval_source: null | {
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }
        kind: string
        kind_label: string
        repeat_interval_days: number | null
        title: string
      }>
      category: string
      category_label: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      demonstration: boolean
      demonstration_label: string
      description: string
      duration: null | {
        source: {
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }
        weeks: number
      }
      educational_goals: Array<string>
      has_eligibility_criteria: boolean
      interest_topics: Array<string>
      limitations: Array<string>
      name: string
      population: string
      program_id: string
      required_evidence: Array<{
        kind: string
        max_age_days?: number
        required: boolean
        rule_id?: string
        test_id?: string
        unit?: string
        version?: null
      }>
      review_status: {
        approval_date: null
        approved_by: null
        status: string
      }
      version: number
    }>
    refused_configuration_codes: Array<string>
    status: string
  }
  "GET /api/v1/programs/enrollments": {
    enrollments: Array<{
      basis: string
      demonstration: boolean
      demonstration_label: string
      eligibility: null | {
        as_of: string
        evaluation_id: string
        matched_conditions: Array<string>
        mode: string
        program_version: number
        risk_evidence: Array<{
          risk_state: string
          rule_id: string
          rule_version: number
        }>
        state: string
        state_reason: null
        supporting_observations: Array<{
          label: string
          observation_id: string
          sample_date: string
          unit_as_reported: string
          value_as_reported: string
        }>
      }
      enrolled_at: string
      evidence_note: null | string
      evidence_status: string
      goals: Array<string>
      id: string
      left_at: null | string
      program: {
        category: string
        category_label: string
        name: string
        program_id: string
        version: number
      }
      program_active: boolean
      status: string
      transitions: Array<{
        action: string
        at: string
        to: string
      }>
      updated_at: string
    }>
    note: string
  }
  "POST /api/v1/programs/enrollments": {
    enrollment: {
      basis: string
      demonstration: boolean
      demonstration_label: string
      eligibility: null | {
        as_of: string
        evaluation_id: string
        matched_conditions: Array<string>
        mode: string
        program_version: number
        risk_evidence: Array<{
          risk_state: string
          rule_id: string
          rule_version: number
        }>
        state: string
        state_reason: null | string
        supporting_observations: Array<{
          label: string
          observation_id: string
          sample_date: string
          unit_as_reported: string
          value_as_reported: string
        }>
      }
      enrolled_at: string
      evidence_note: null
      evidence_status: string
      goals: Array<string>
      id: string
      left_at: null
      program: {
        category: string
        category_label: string
        name: string
        program_id: string
        version: number
      }
      program_active: null
      status: string
      transitions: Array<{
        action: string
        at: string
        to: string
      }>
      updated_at: string
    }
  }
  "PATCH /api/v1/programs/enrollments/{enrollment_id}": {
    enrollment: {
      basis: string
      demonstration: boolean
      demonstration_label: string
      eligibility: {
        as_of: string
        evaluation_id: string
        matched_conditions: Array<string>
        mode: string
        program_version: number
        risk_evidence: Array<{
          risk_state: string
          rule_id: string
          rule_version: number
        }>
        state: string
        state_reason: null
        supporting_observations: Array<{
          label: string
          observation_id: string
          sample_date: string
          unit_as_reported: string
          value_as_reported: string
        }>
      }
      enrolled_at: string
      evidence_note: null
      evidence_status: string
      goals: Array<string>
      id: string
      left_at: null | string
      program: {
        category: string
        category_label: string
        name: string
        program_id: string
        version: number
      }
      program_active: null
      status: string
      transitions: Array<{
        action: string
        at: string
        to: string
      }>
      updated_at: string
    }
  }
  "DELETE /api/v1/programs/enrollments/{enrollment_id}": {
    activity_records_deleted: number
    deleted: boolean
  }
  "POST /api/v1/programs/enrollments/{enrollment_id}/activities": {
    activity: {
      activity_id: string
      at: string
      id: string
    }
  }
  "GET /api/v1/programs/enrollments/{enrollment_id}/progress": {
    activities: Array<{
      activity_id: string
      completions: number
      interval_source: null | {
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }
      kind: string
      kind_label: string
      last_completed_at: null | string
      next_reminder_date: null | string
      repeat_interval_days: number | null
      title: string
    }>
    enrollment: {
      basis: string
      demonstration: boolean
      demonstration_label: string
      eligibility: null | {
        as_of: string
        evaluation_id: string
        matched_conditions: Array<string>
        mode: string
        program_version: number
        risk_evidence: Array<{
          risk_state: string
          rule_id: string
          rule_version: number
        }>
        state: string
        state_reason: null | string
        supporting_observations: Array<{
          label: string
          observation_id: string
          sample_date: string
          unit_as_reported: string
          value_as_reported: string
        }>
      }
      enrolled_at: string
      evidence_note: null | string
      evidence_status: string
      goals: Array<string>
      id: string
      left_at: null
      program: {
        category: string
        category_label: string
        name: string
        program_id: string
        version: number
      }
      program_active: null
      status: string
      transitions: Array<{
        action: string
        at: string
        to: string
      }>
      updated_at: string
    }
    goal_check_ins: Array<{
      at: string
      goal_status: string
      note: string
    }>
    goals: Array<string>
    lab_history: Array<{
      comparator: null
      data_quality_status: string
      sample_date: string
      test_id: string
      test_name: string
      unit: string
      value: string
    }> | null
    lab_history_note: null | string
    log: Array<{
      activity_id: string
      at: string
      goal_status: null | string
      id: string
      note: null | string
    }>
    note: string
    summary: {
      activities_completed: number
      activities_total: number
      activity_completion_percent: number
      measures: string
      total_completions: number
    }
  }
  "GET /api/v1/programs/evaluations/{evaluation_id}/reproduce": {
    checksums_verified: boolean
    engine_version_now: string
    engine_version_stored: string
    evaluation_id: string
    identical: boolean
  }
  "GET /api/v1/programs/readiness": {
    categories_without_programs: Array<string>
    demonstration_label: null
    environment: string
    mode: null
    note: string
    prioritization_policy: {
      effect: string
      status: string
    }
    programs: Array<unknown>
    refused_configuration_codes: Array<unknown>
    status: string
    synthetic_configurations_allowed: boolean
  }
  "GET /api/v1/programs/recommendations": {
    as_of?: string
    counts?: {
      configuration_unavailable: number
      eligible: number
      insufficient_information: number
      not_applicable: number
      not_eligible: number
    }
    critical_notice_text: null | string
    critical_notices: Array<{
      message: string
      observation_id: string
      sample_date: string
      source: string
      test_id: string
      test_name: string
      unit: string
      value: string
    }>
    data_quality?: {
      considered: number
      eligible: number
      excluded: Array<{
        observation_id: string
        reasons: Array<string>
        test_id: string
      }>
      interface_version: string
      note: string
      operation: string
    }
    demonstration: boolean
    demonstration_label: null | string
    engine_version?: string
    environment?: string
    evaluated_at?: string
    evaluation_id?: string
    evaluation_status?: string
    message?: string
    mode?: string
    note: string
    priority: string
    programs: Array<{
      activities: Array<{
        activity_id: string
        content_sources: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        description: string
        interval_source: null | {
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }
        kind: string
        kind_label: string
        repeat_interval_days: number | null
        title: string
      }>
      category: string
      category_label: string
      clinical_references: Array<{
        organization: string
        publication_date: null
        section: null
        title: string
        url: null
        version: null
      }>
      demonstration: boolean
      demonstration_label: null | string
      description: string
      duration: null | {
        source: {
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }
        weeks: number
      }
      educational_goals: Array<string>
      eligibility: {
        approval_date: null | string
        approver_name: null | string
        as_of: string
        category: string
        checksum: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        criteria: null | {
          children?: Array<{
            description: string
            obs?: string
            observed?: string
            reason: null | string
            ref?: string
            result: boolean | null
            rule_id?: string
            test_id?: string
            type: string
            unit?: string
          }>
          description?: string
          obs?: string
          observed?: string
          reason?: null | string
          result: boolean | null
          test_id?: string
          type: string
          unit?: string
        }
        engine_version: string
        exclusions: null | {
          description: string
          obs: string
          observed?: string
          reason: null | string
          result: boolean | null
          test_id: string
          type: string
          unit?: string
        }
        follow_up_guidance: Array<string>
        interest: {
          matches_stated_interest: boolean
          note: null
          stated_topics_matched: Array<unknown>
        }
        limitations: Array<string>
        matched_conditions: Array<string>
        matched_exclusions: Array<string>
        missing_information: Array<{
          explanation: string
          label: string
          reason: string
          ref: string
          required: boolean
        }>
        mode: string
        name: string
        note: null | string
        personalized: boolean
        population: string
        program_id: string
        risk_evidence: Array<{
          ref: string
          risk_evaluation_id: null | string
          risk_state: null | string
          rule_checksum: null | string
          rule_id: string
          rule_version: number | null
          usable: boolean
        }>
        state: string
        state_reason: null | string
        supporting_observations: Array<{
          comparator: null
          label: string
          observation_id: string
          ref: string
          report_id: string
          sample_date: string
          test_id: string
          unit_as_reported: string
          usable: boolean
          value_as_reported: string
        }>
        version: number
        vital_score_evidence: null
      }
      enrollment: null | {
        id: string
        status: string
      }
      has_eligibility_criteria: boolean
      interest: {
        matches_stated_interest: boolean
        note: null | string
        stated_topics_matched: Array<string>
      }
      interest_topics: Array<string>
      is_primary: boolean
      limitations: Array<string>
      name: string
      population: string
      program_id: string
      required_evidence: Array<{
        kind: string
        max_age_days?: number
        required: boolean
        rule_id?: string
        test_id?: string
        unit?: string
        version?: null
      }>
      review_status: {
        approval_date: null | string
        approved_by: null | string
        status: string
      }
      version: number
      why_shown: string
    }>
    refused_configuration_codes: Array<string>
    selection: null | {
      eligible_programs: Array<string>
      explanation: string
      policy: null | {
        approval_date: null | string
        approver_name: null | string
        checksum: string
        mode: string
        policy_id: string
        rationale: string
        tie_break: string
        tie_break_text: string
        title: string
        version: number
      }
      primary: null | {
        matched_entry: {
          category: string
        }
        policy_position: number
        program_id: string
        version: number
      }
      ranked: boolean
      status: string
    }
    stated_interests?: Array<string>
    status: string
  }
  "GET /api/v1/risks": {
    as_of?: string
    categories: Array<{
      catalogue_gaps?: Array<string>
      category: string
      label: string
      message: null | string
      rules: Array<{
        approval_date: null | string
        approver_name: null | string
        as_of: string
        category: string
        checksum: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        conditions: {
          children?: Array<{
            description: string
            obs: string
            observed?: string
            reason: null | string
            result: boolean | null
            test_id: string
            type: string
            unit?: string
          }>
          description?: string
          obs?: string
          observed?: string
          reason?: null | string
          result: boolean | null
          test_id?: string
          type: string
          unit?: string
        }
        engine_version: string
        flag_label: null | string
        follow_up_guidance: Array<string>
        limitations: Array<string>
        matched_conditions: Array<string>
        missing_information: Array<{
          explanation: string
          label: string
          reason: string
          ref: string
          required: boolean
          test_id: string
        }>
        mode: string
        note: null | string
        population: string
        rule_id: string
        state: string
        state_reason: null | string
        supporting_observations: Array<{
          comparator: null
          interpretation_state: string
          label: string
          observation_id: string
          ref: string
          report_id: string
          rule_unit: string
          sample_date: string
          test_id: string
          unit_as_reported: string
          usable: boolean
          value_as_reported: string
          value_used: string
        }>
        title: string
        version: number
      }>
      state: string
    }>
    counts?: {
      insufficient_data: number
      not_applicable: number
      rule_matched: number
      rule_not_matched: number
    }
    critical_notice_text?: null | string
    critical_notices: Array<{
      message: string
      observation_id: string
      sample_date: string
      source: string
      test_id: string
      test_name: string
      unit: string
      value: string
    }>
    data_quality?: {
      considered: number
      eligible: number
      excluded: Array<{
        observation_id: string
        reasons: Array<string>
        test_id: string
      }>
      interface_version: string
      note: string
      operation: string
    }
    demonstration: boolean
    demonstration_label: null | string
    engine_version?: string
    environment?: string
    evaluated_at?: string
    evaluation_id?: string
    evaluation_status?: string
    message?: string
    mode?: string
    note: string
    priority?: string
    refused_configuration_codes: Array<string>
    review_status: {
      rules?: Array<{
        approval_date: null | string
        approved_by: null | string
        rule_id: string
        version: number
      }>
      status: string
    }
    status: string
  }
  "GET /api/v1/risks/{evaluation_id}": {
    as_of: string
    categories: Array<{
      catalogue_gaps: Array<string>
      category: string
      label: string
      message: null | string
      rules: Array<{
        approval_date: null
        approver_name: null
        as_of: string
        category: string
        checksum: string
        clinical_references: Array<{
          organization: string
          publication_date: null
          section: null
          title: string
          url: null
          version: null
        }>
        conditions: {
          children?: Array<{
            description: string
            obs: string
            observed: string
            reason: null
            result: boolean
            test_id: string
            type: string
            unit: string
          }>
          description?: string
          obs?: string
          observed?: string
          reason?: null | string
          result: boolean | null
          test_id?: string
          type: string
          unit?: string
        }
        engine_version: string
        flag_label: null | string
        follow_up_guidance: Array<string>
        limitations: Array<string>
        matched_conditions: Array<string>
        missing_information: Array<{
          explanation: string
          label: string
          reason: string
          ref: string
          required: boolean
          test_id: string
        }>
        mode: string
        note: null | string
        population: string
        rule_id: string
        state: string
        state_reason: null | string
        supporting_observations: Array<{
          comparator: null
          interpretation_state: string
          label: string
          observation_id: string
          ref: string
          report_id: string
          rule_unit: string
          sample_date: string
          test_id: string
          unit_as_reported: string
          usable: boolean
          value_as_reported: string
          value_used: string
        }>
        title: string
        version: number
      }>
      state: string
    }>
    counts: {
      insufficient_data: number
      not_applicable: number
      rule_matched: number
      rule_not_matched: number
    }
    critical_notice_text: null
    critical_notices: Array<unknown>
    data_quality: {
      considered: number
      eligible: number
      excluded: Array<unknown>
      interface_version: string
      note: string
      operation: string
    }
    demonstration: boolean
    demonstration_label: string
    engine_version: string
    evaluated_at: string
    evaluation_id: string
    evaluation_status: string
    mode: string
    note: string
    priority: string
    refused_configuration_codes: Array<unknown>
    review_status: {
      rules: Array<{
        approval_date: null
        approved_by: null
        rule_id: string
        version: number
      }>
      status: string
    }
    status: string
  }
  "GET /api/v1/risks/{evaluation_id}/reproduce": {
    engine_version_now: string
    engine_version_stored: string
    evaluation_id: string
    identical: boolean
    rule_checksums_verified: boolean
  }
  "GET /api/v1/risks/history": {
    evaluations: Array<{
      as_of: string
      changes_from_previous: Array<{
        assessment: null
        from: string
        rule_id: string
        to: string
        version: number
      }>
      critical_notice_count: number
      demonstration: boolean
      demonstration_label: string
      evaluated_at: string
      evaluation_id: string
      evaluation_status: string
      mode: string
      results: Array<{
        category: string
        rule_id: string
        state: string
        version: number
      }>
    }>
    note: string
    order: string
  }
  "GET /api/v1/risks/readiness": {
    categories: Array<{
      catalogue_tests_available: Array<string>
      category: string
      label: string
      not_in_catalogue: Array<string>
      rules: Array<unknown>
      status: string
    }>
    demonstration_label: null
    environment: string
    mode: null
    note: string
    refused_configuration_codes: Array<unknown>
    status: string
    synthetic_rules_allowed: boolean
    terminology_verified: boolean
  }
  "GET /api/v1/vita/context": {
    consents: {
      conversation_memory: boolean
      health_data_storage: boolean
      health_tracking: boolean
      lab_report_processing: boolean
      medical_history_storage: boolean
      personalized_ai: boolean
    }
    history?: Array<{
      id: string
      label: string
      source: null | string
      state: string
      state_text: string
      value: null
      verification_status: null | string
    }>
    lab_reports?: Array<unknown>
    lifestyle?: Array<{
      id: string
      label: string
      source: null
      state: string
      state_text: string
      value: null
      verification_status: null
    }>
    message?: string
    missing?: Array<{
      label: string
      pending_confirmation?: number
      state: string
    }>
    notes?: Array<string>
    reason?: string
    status: string
    vitals?: Array<{
      date: string
      kind: string
      label: string
      limitations: Array<string>
      method: string
      source: string
      unit: string
      value: string
      verification_status: string
    }>
  }
  "GET /api/v1/vita/conversations": {
    conversations: Array<{
      created_at: string
      expires_at: string
      id: string
      message_count: number
      title: string
      updated_at: string
    }>
    memory_enabled: boolean
    page?: number
    per_page?: number
    total?: number
    page_size?: number
  }
  "POST /api/v1/vita/conversations": {
    created_at: string
    expires_at: string
    id: string
    message_count: number
    title: string
    updated_at: string
  }
  "DELETE /api/v1/vita/conversations": {
    deleted: number
  }
  "GET /api/v1/vita/conversations/{conv_id}": {
    created_at: string
    expires_at: string
    id: string
    messages: Array<{
      created_at: string
      id: string
      response?: {
        answer_state?: null | string
        assistant: {
          mode: string
          reason: string
        }
        blocks: Array<{
          abstention?: null
          body?: null
          changes?: Array<unknown>
          evidence_notes?: Array<unknown>
          items?: Array<{
            date: string
            kind: string
            label: string
            limitations: Array<string>
            method: string
            source: string
            unit: string
            value: string
            verification_status: string
          }>
          kind?: string
          limitations?: Array<unknown>
          link?: string
          notice?: null
          parts?: Array<unknown>
          pending_confirmation?: number
          premise_notice?: null
          query_class?: string
          question?: string
          read_as?: Array<unknown>
          response?: null
          sentences?: Array<{
            citations: Array<number>
            text: string
          }>
          status?: string
          subject?: null
          text?: string
          title?: null | string
          tone?: string
          topic_notices?: Array<unknown>
          total_confirmed?: number
          type: string
          unit?: string
        }>
        citations: Array<{
          applicability: Array<unknown>
          chunk_id: string
          content_kind: null
          doc_key: string
          excerpt: string
          geography: Array<unknown>
          n: number
          organization: string
          page: null
          passages: Array<{
            excerpt: string
            page: null
            section: string
          }>
          population: Array<unknown>
          publication_date: null | string
          review_status: string
          section: string
          source_url: string
          title: string
          version: number
        }>
        content_release?: {
          policy: string
          reason: string
          status: string
        }
        conversation: {
          created_at: string
          expires_at: string
          id: string
          title: string
          updated_at: string
        }
        disclaimer: string
        emergency?: {
          call: string
          call_label: string
          context: string
          mental_health: {
            alt_number: string
            label: string
            name: string
            number: string
          }
          outside_india: string
          pathway: string
        }
        emergency_banner?: null
        generation: {
          dropped_sentences?: Record<string, never>
          fallback_reason?: null
          mode: string
          policy_mode?: string
          policy_reason?: string
          provider?: string
        }
        mode: string
        personal_context_used: boolean
        records_used: Array<{
          count: number
          group: string
          label: string
          latest_date: string
          link: string
        }>
        response?: {
          blocks: Array<{
            items?: Array<string>
            kind: string
            level?: string
            text?: string
            title?: string
          }>
          content_refs: Record<string, never>
          content_release: {
            instructions: string
            policy: string
            reason: null
            released: number
            status: string
            total: number
          }
          emergency: {
            categories: Array<string>
            labels: Array<string>
            number: string
          }
          intent: string
          text: string
          title: string
          type: string
        }
        status: string
        stored: boolean
        tools_used: Array<unknown>
        unreviewed?: boolean
      }
      role: string
      text?: string
    }>
    title: string
    updated_at: string
  }
  "PATCH /api/v1/vita/conversations/{conv_id}": {
    created_at: string
    expires_at: string
    id: string
    title: string
    updated_at: string
  }
  "DELETE /api/v1/vita/conversations/{conv_id}": {
    deleted: number
  }
  "POST /api/v1/vita/messages": {
    answer_state: null | string
    assistant: {
      mode: string
      reason: string
    }
    blocks: Array<{
      abstention?: null | {
        explanation: string
        next_steps: Array<string>
        reason: string
      }
      assessment?: string
      body?: null
      changes?: Array<{
        component: string
        difference: string
        from: string
        from_date: string
        to: string
        to_date: string
        unit: string
      }>
      consents_missing?: Array<unknown>
      emergency?: null | string
      evidence_notes?: Array<unknown>
      group?: string
      item_count?: number
      items?: Array<{
        comparator?: null
        date?: string
        kind?: string
        label: string
        limitations?: Array<string>
        method?: string
        printed_flag_text?: null | string
        reference_range_text?: string
        report_id?: string
        section?: string
        source?: string
        state?: string
        test_id?: string
        unit?: string
        value?: string
        verification_status?: string
      }>
      kind?: string
      limitations?: Array<unknown>
      link?: string
      note?: string
      notice?: null
      parts?: Array<{
        id: string
        sentences: Array<{
          citations: Array<number>
          text: string
        }>
        title: string
      }>
      pending_confirmation?: number
      premise_notice?: null
      query_class?: string
      question?: string
      read_as?: Array<{
        read: string
        typed: string
      }>
      recorded_count?: number
      response?: null
      sentences?: Array<{
        citations: Array<number>
        text: string
      }>
      status?: string
      subject?: null | string
      suggestions?: Array<{
        personal: boolean
        status?: boolean
        text: string
      }>
      text?: string
      title?: null | string
      tone?: string
      topic_notices?: Array<string>
      total_confirmed?: number
      type: string
      unit?: string
    }>
    citations: Array<{
      applicability: Array<unknown>
      chunk_id: string
      content_kind: null
      doc_key: string
      excerpt: string
      geography: Array<unknown>
      n: number
      organization: string
      page: null
      passages: Array<{
        excerpt: string
        page: null
        section: string
      }>
      population: Array<unknown>
      publication_date: null | string
      review_status: string
      section: string
      source_url: string
      title: string
      version: number
    }>
    conversation: null | {
      created_at: string
      expires_at: string
      id: string
      title: string
      updated_at: string
    }
    disclaimer: string
    emergency?: {
      call: string
      call_label: string
      context: string
      mental_health: {
        alt_number: string
        label: string
        name: string
        number: string
      }
      outside_india: string
      pathway: string
    }
    emergency_banner?: null | string
    generation: {
      dropped_sentences?: {
        unsupported_number?: number
      }
      fallback_reason?: null
      mode?: string
      policy_mode?: string
      policy_reason?: string
      provider?: string
    }
    mode: string
    personal_context_used: boolean
    personal_refusal?: string
    records_used: Array<{
      count: number
      group: string
      label: string
      latest_date: null | string
      link: string
    }>
    refusal?: {
      reason: string
    }
    response?: {
      blocks: Array<{
        items?: Array<{
          title: string
          url: string
        } | string>
        kind: string
        level?: string
        ordered?: boolean
        text?: string
        title?: string
      }>
      content_refs?: Record<string, string>
      content_release?: {
        instructions: string
        policy: string
        reason: null | string
        released: number
        status: string
        total: number
      }
      emergency: null | {
        categories: Array<string>
        labels: Array<string>
        number: string
      }
      intent?: string
      language_notice?: string
      pathway?: {
        context: string
        id: string
        review_status: string
        sources: Array<{
          source_id: string
          url: string
        }>
        version: string
      }
      text: string
      title: string
      type: string
    }
    status: string
    storage_note?: string
    stored: boolean
    tools_used: Array<unknown>
    unreviewed?: boolean
  }
  "GET /api/v1/vita/status": {
    assistant: {
      mode: string
      note: string
      tools: number
    }
    consents: {
      conversation_memory: boolean
      health_data_storage: boolean
      health_tracking: boolean
      lab_report_processing: boolean
      medical_history_storage: boolean
      personalized_ai: boolean
    }
    disclaimer: string
    emergency: {
      call: string
      call_label: string
      mental_health: {
        alt_number: string
        label: string
        name: string
        number: string
      }
      outside_india: string
    }
    generation: {
      approved_models: Array<unknown>
      evaluated_not_approved: Array<string>
      mode: string
      note: string
    }
    memory: {
      available: boolean
      retention_days: number
    }
    personal: {
      available: boolean
      message: null | string
      reason: null | string
    }
    sources: {
      approved: number
      unreviewed_allowed: boolean
    }
    suggestions: Array<{
      personal: boolean
      status?: boolean
      text: string
    }>
  }
  "GET /api/v1/vita/tools": {
    note: string
    schema_version: string
    tools: Array<{
      authorized: boolean
      capability: string
      description: string
      group: string
      name: string
      personal: boolean
      reason: null | string
      title: string
    }>
  }
  "GET /api/v1/vital-score": {
    as_of?: string
    calculated_at?: string
    clinical_validation: {
      approval_date?: null | string
      approved_by?: null | string
      demonstration: boolean
      label?: null | string
      status: string
    }
    confidence?: {
      coverage: string
      label: null
      label_source: null
      method: string
    }
    coverage?: {
      domains_configured: number
      domains_scored: number
      method: string
      min_domain_coverage: string
      min_overall_coverage: string
      parameters_configured: number
      parameters_used: number
      value: string
    }
    data_quality?: {
      considered: number
      eligible: number
      excluded: Array<{
        observation_id: string
        reasons: Array<string>
        test_id: string
      }>
      interface_version: string
      note: string
      operation: string
    }
    demonstration?: boolean
    demonstration_label?: null | string
    domains: Array<{
      configured_weight: string
      coverage: string
      domain_id: string
      label: string
      parameters_configured: number
      parameters_used: number
      score: null | string
      status: string
      weight_share_in_overall: null | string
    }>
    environment?: string
    explanation?: Array<string>
    formula?: {
      checksum: string
      engine_version: string
      formula_id: string
      title: string
      version: number
    }
    limitations?: Array<string>
    message?: string
    missing_data_note?: string
    missing_parameters?: Array<{
      domain: string
      explanation: string
      label: string
      parameter_id: string
      reason: string
    }>
    note?: string
    overall_score: null | string
    parameters?: Array<{
      configured_weight: string
      contribution_to_domain: null | string
      contribution_to_overall: null | string
      domain: string
      excluded_explanation: null | string
      excluded_reason: null | string
      input: null | {
        canonical_unit: string
        canonical_value: string
        comparator: null
        observation_id: string
        report_id: string
        sample_date: string
        test_id: string
        unit: string
        value: string
      }
      label: string
      parameter_id: string
      parameter_score: null | string
      sample_age_days: number | null
      test_id: string
      unit: string
      used: boolean
      value_used: null | string
      weight_share_in_domain: null | string
    }>
    population?: string
    references?: Array<{
      organization: string
      publication_date: null
      section: null
      title: string
      url: null
      version: null
    }>
    refused_configuration_codes?: Array<string>
    scale?: {
      decimal_places: number
      max: string
      min: string
    }
    snapshot_id?: string
    snapshot_status?: string
    status: string
    status_reason?: null | string
  }
  "GET /api/v1/vital-score/domains": {
    change_note?: string
    clinical_validation: {
      approval_date?: null
      approved_by?: null
      demonstration: boolean
      label?: string
      status: string
    }
    demonstration?: boolean
    demonstration_label?: string
    domain_history: {
      heart?: Array<{
        as_of: string
        coverage: string
        score: string
        snapshot_id: string
      }>
      liver_kidney?: Array<{
        as_of: string
        coverage: string
        score: null
        snapshot_id: string
      }>
      metabolic?: Array<{
        as_of: string
        coverage: string
        score: string
        snapshot_id: string
      }>
      nutrition?: Array<{
        as_of: string
        coverage: string
        score: null
        snapshot_id: string
      }>
    }
    domains: Array<{
      configured_weight: string
      coverage: string
      domain_id: string
      label: string
      parameters: Array<{
        configured_weight: string
        contribution_to_domain: null | string
        contribution_to_overall: null | string
        domain: string
        excluded_explanation: null | string
        excluded_reason: null | string
        input: null | {
          canonical_unit: string
          canonical_value: string
          comparator: null
          observation_id: string
          report_id: string
          sample_date: string
          test_id: string
          unit: string
          value: string
        }
        label: string
        parameter_id: string
        parameter_score: null | string
        sample_age_days: number | null
        test_id: string
        unit: string
        used: boolean
        value_used: null | string
        weight_share_in_domain: null | string
      }>
      parameters_configured: number
      parameters_used: number
      score: null | string
      status: string
      weight_share_in_overall: null | string
    }>
    environment?: string
    formula?: {
      checksum: string
      engine_version: string
      formula_id: string
      title: string
      version: number
    }
    message?: string
    note?: string
    overall_score?: null
    refused_configuration_codes?: Array<unknown>
    status: string
  }
  "GET /api/v1/vital-score/history": {
    change_note: string
    order: string
    snapshots: Array<{
      as_of: string
      calculated_at: string
      change_from_previous: null | {
        assessment: null
        comparable: boolean
        delta: null | string
        domain_deltas?: {
          heart: string
          liver_kidney: null
          metabolic: string
          nutrition: null
        }
        reason: null | string
      }
      clinical_validation: {
        approval_date: null
        approved_by: null
        demonstration: boolean
        label: string
        status: string
      }
      confidence: {
        coverage: string
        label: null
        label_source: null
        method: string
      }
      contributing_parameters: Array<{
        contribution_to_overall: string
        domain: string
        label: string
        parameter_id: string
      }>
      coverage: {
        domains_configured: number
        domains_scored: number
        method: string
        min_domain_coverage: string
        min_overall_coverage: string
        parameters_configured: number
        parameters_used: number
        value: string
      }
      demonstration: boolean
      demonstration_label: string
      domains: Array<{
        configured_weight: string
        coverage: string
        domain_id: string
        label: string
        parameters_configured: number
        parameters_used: number
        score: null | string
        status: string
        weight_share_in_overall: null | string
      }>
      formula: {
        checksum: string
        engine_version: string
        formula_id: string
        title: string
        version: number
      }
      missing_parameters: Array<string>
      overall_score: null | string
      scale: {
        decimal_places: number
        max: string
        min: string
      }
      snapshot_id: string
      snapshot_status: string
      status: string
    }>
    trend_assessment: null
  }
  "GET /api/v1/vital-score/readiness": {
    demonstration_label: null | string
    environment: string
    formula: null | {
      approval_date: null
      approved_by: null
      checksum: string
      formula_id: string
      version: number
    }
    mode: null | string
    note: string
    proposed_domains_note: string
    refused_configuration_codes: Array<unknown>
    status: string
    synthetic_configurations_allowed: boolean
  }
  "GET /api/v1/vital-score/snapshots/{snapshot_id}/reproduce": {
    configuration_checksum_verified: boolean
    engine_version_now: string
    engine_version_stored: string
    identical: boolean
    snapshot_id: string
  }
}

export type Answer<K extends keyof Answers> = Answers[K]
