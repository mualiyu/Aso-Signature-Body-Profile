import { defineStore } from 'pinia'
import { api } from '@/api'

const CM_PER_INCH = 2.54
const KG_PER_LB = 0.45359237

// Bump when the data-use notice wording changes so the store can track which
// version each customer was shown. Keep in sync with SaveStep.vue's copy.
export const NOTICE_VERSION = '2026-07-18'

export const STEPS = ['basics', 'calculating', 'review', 'fit', 'photos', 'save']

// Steps that show in the progress bar (calculating is a transient interstitial).
export const PROGRESS_STEPS = ['basics', 'review', 'fit', 'photos', 'save']

export const useWizard = defineStore('wizard', {
  state: () => ({
    token: '',
    demo: false,
    status: 'idle', // idle | loading | ready | error
    error: '',

    customer: { gender: 'female', unit: 'inches', name: null },
    fields: [],
    fitOptions: { fit_preferences: {}, fit_note_options: {} },
    returnUrl: null,
    defaultMethod: 'auto',
    calculatingMinMs: 1800,
    existingProfile: null,
    privacyPolicyUrl: null,

    unit: 'inches',
    gender: 'female',
    inputs: { height: null, weight: null, age: null },

    estimates: {}, // slug -> { value, source, confidence, group, label, confirmed }
    methodUsed: '',

    fit: { fit_preference: null, fit_notes: [], fit_notes_other: '' },

    photos: { front: null, side: null, back: null, other: null },

    profileName: 'My Measurements',

    step: 'basics',
    estimating: false,
    saving: false,
    saved: false,
    saveMessage: '',
  }),

  getters: {
    basicsComplete: (s) =>
      Number(s.inputs.height) > 0 &&
      Number(s.inputs.weight) > 0 &&
      Number(s.inputs.age) > 0,

    isMetric: (s) => s.unit === 'cm',

    groupedFields: (s) => {
      const groups = {}
      for (const f of s.fields) {
        ;(groups[f.group] ||= []).push(f)
      }
      return groups
    },

    orderedSlugs: (s) => s.fields.map((f) => f.slug),

    completeness: (s) => {
      const total = s.fields.length
      if (!total) return { total: 0, filled: 0, percent: 0 }
      let filled = 0
      for (const f of s.fields) {
        const v = s.estimates[f.slug]?.value
        if (v != null && Number(v) > 0) filled++
      }
      return { total, filled, percent: Math.round((filled / total) * 100) }
    },

    stepIndex: (s) => STEPS.indexOf(s.step),

    progressIndex: (s) => {
      const idx = PROGRESS_STEPS.indexOf(s.step)
      return idx === -1 ? PROGRESS_STEPS.indexOf('review') : idx
    },
  },

  actions: {
    async initSession(token) {
      this.token = token
      this.status = 'loading'
      this.error = ''

      try {
        const data = await api.session(token)
        this.customer = data.customer
        this.fields = data.fields
        this.fitOptions = data.fit_options
        this.returnUrl = data.return_url
        this.defaultMethod = data.default_method || 'auto'
        this.calculatingMinMs = data.calculating_min_ms || 1800
        this.existingProfile = data.existing_profile
        this.privacyPolicyUrl = data.privacy_policy_url || null

        this.unit = data.customer.unit || 'inches'
        this.gender = data.customer.gender || 'female'

        this.hydrateFromExisting()
        this.status = 'ready'
      } catch (err) {
        this.status = 'error'
        this.error = err.message || 'Could not start the session.'
      }
    },

    // Client-only preview (no signed token). Lets you view the full flow
    // locally; saving is disabled because there's no store to persist to.
    initDemo() {
      this.demo = true
      this.fields = [
        { slug: 'shoulder', label: 'Shoulder', group: 'upper_body' },
        { slug: 'bust', label: 'Bust', group: 'upper_body' },
        { slug: 'waist', label: 'Waist', group: 'upper_body' },
        { slug: 'round_sleeve', label: 'Round Sleeve', group: 'upper_body' },
        { slug: 'sleeve_length', label: 'Sleeve Length', group: 'upper_body' },
        { slug: 'top_length', label: 'Kaftan Length', group: 'upper_body' },
        { slug: 'hip', label: 'Hip', group: 'lower_body' },
        { slug: 'dress_length', label: 'Dress Length', group: 'lower_body' },
        { slug: 'thighs_laps', label: 'Thighs/Laps', group: 'lower_body' },
        { slug: 'round_knee', label: 'Round Knee', group: 'lower_body' },
        { slug: 'trouser_length', label: 'Trouser Length', group: 'lower_body' },
      ]
      this.fitOptions = {
        fit_preferences: {
          slim_fit: 'Slim Fit',
          regular_fit: 'Regular Fit',
          relaxed_fit: 'Relaxed Fit',
          flowing_loose_fit: 'Flowing/Loose Fit',
        },
        fit_note_options: {
          broad_shoulders: 'Broad shoulders',
          long_arms: 'Long arms',
          large_hips: 'Large hips',
          big_tummy: 'Big tummy',
          tall_frame: 'Tall frame',
          short_frame: 'Short frame',
          other: 'Other',
        },
      }
      this.gender = 'female'
      this.unit = 'inches'
      this.status = 'ready'
    },

    hydrateFromExisting() {
      const p = this.existingProfile
      if (!p) return

      if (p.profile_name) this.profileName = p.profile_name
      if (p.fit_preference) this.fit.fit_preference = p.fit_preference
      if (Array.isArray(p.fit_notes)) this.fit.fit_notes = [...p.fit_notes]
      if (p.fit_notes_other) this.fit.fit_notes_other = p.fit_notes_other
      if (p.inputs) {
        this.inputs.height = p.inputs.height ?? null
        this.inputs.weight = p.inputs.weight ?? null
        this.inputs.age = p.inputs.age ?? null
      }
    },

    toggleUnit(next) {
      if (next === this.unit) return

      const convert = (val, kind) => {
        if (val == null || val === '') return val
        const n = Number(val)
        if (next === 'cm') {
          return Number((kind === 'len' ? n * CM_PER_INCH : n / KG_PER_LB).toFixed(1))
        }
        return Number((kind === 'len' ? n / CM_PER_INCH : n * KG_PER_LB).toFixed(1))
      }

      this.inputs.height = convert(this.inputs.height, 'len')
      this.inputs.weight = convert(this.inputs.weight, 'mass')
      this.unit = next
    },

    setStep(step) {
      this.step = step
    },

    async runEstimate(method) {
      this.estimating = true
      this.error = ''
      const started = Date.now()

      try {
        const payload = {
          gender: this.gender,
          unit: this.unit,
          method: method || this.defaultMethod || 'auto',
          inputs: {
            height: Number(this.inputs.height),
            weight: Number(this.inputs.weight),
            age: Number(this.inputs.age),
            fit_preference: this.fit.fit_preference,
            fit_notes: this.fit.fit_notes,
          },
          fields: this.fields.map((f) => ({ slug: f.slug, label: f.label, group: f.group })),
        }

        const data = await api.estimate(payload)
        this.applyEstimates(data)

        // Enforce a minimum "calculating" display for the UX beat.
        const elapsed = Date.now() - started
        const wait = Math.max(0, this.calculatingMinMs - elapsed)
        if (wait) await new Promise((r) => setTimeout(r, wait))
      } catch (err) {
        this.error = err.message || 'Estimation failed.'
      } finally {
        this.estimating = false
      }
    },

    async runPhotoEstimate() {
      const files = Object.values(this.photos).filter(Boolean).map((p) => p.file)
      if (!files.length) return

      this.estimating = true
      try {
        const data = await api.estimatePhoto(
          {
            gender: this.gender,
            unit: this.unit,
            inputs: {
              height: Number(this.inputs.height),
              weight: Number(this.inputs.weight),
              age: Number(this.inputs.age),
              fit_preference: this.fit.fit_preference,
              fit_notes: this.fit.fit_notes,
            },
            fields: this.fields.map((f) => ({ slug: f.slug, label: f.label, group: f.group })),
          },
          files,
        )
        this.applyEstimates(data)
      } catch (err) {
        this.error = err.message || 'Photo estimation failed.'
      } finally {
        this.estimating = false
      }
    },

    applyEstimates(data) {
      this.methodUsed = data.method_used
      const returned = data.measurements || {}
      const next = {}

      // Seed an entry for every requested field so its label renders and it
      // stays editable even when the estimator didn't return a value for it.
      for (const f of this.fields) {
        const mv = returned[f.slug]
        next[f.slug] = {
          value: mv ? mv.value : null,
          source: mv ? mv.source : 'manual',
          confidence: mv ? mv.confidence : null,
          group: f.group || 'custom',
          label: f.label || f.slug,
          confirmed: false,
        }
      }

      // Include any extra slugs the estimator returned that aren't in fields.
      for (const [slug, mv] of Object.entries(returned)) {
        if (next[slug]) continue
        next[slug] = {
          value: mv.value,
          source: mv.source,
          confidence: mv.confidence,
          group: 'custom',
          label: slug,
          confirmed: false,
        }
      }

      this.estimates = next
    },

    updateValue(slug, value) {
      if (!this.estimates[slug]) return
      this.estimates[slug].value = value === '' ? null : Number(value)
      this.estimates[slug].confirmed = true
    },

    confirmValue(slug) {
      if (this.estimates[slug]) this.estimates[slug].confirmed = true
    },

    toggleFitNote(key) {
      const i = this.fit.fit_notes.indexOf(key)
      if (i === -1) this.fit.fit_notes.push(key)
      else this.fit.fit_notes.splice(i, 1)
    },

    setPhoto(slot, file) {
      if (!file) {
        this.photos[slot] = null
        return
      }
      this.photos[slot] = { file, preview: URL.createObjectURL(file), name: file.name }
    },

    async save() {
      this.saving = true
      this.error = ''

      if (this.demo) {
        await new Promise((r) => setTimeout(r, 700))
        this.saved = true
        this.saveMessage = 'Preview mode — profile not persisted.'
        this.saving = false
        return { saved: false }
      }

      try {
        const measurements = {}
        for (const [slug, m] of Object.entries(this.estimates)) {
          if (m.value != null && Number(m.value) > 0) {
            measurements[slug] = { value: Number(m.value), group: m.group }
          }
        }

        const payload = {
          token: this.token,
          profile_name: this.profileName || 'My Measurements',
          gender: this.gender,
          unit: this.unit,
          fit_preference: this.fit.fit_preference,
          fit_notes: this.fit.fit_notes,
          fit_notes_other: this.fit.fit_notes_other || null,
          measurements,
          custom: [],
          photo_refs: Object.values(this.photos)
            .filter(Boolean)
            .map((p) => p.name),
          inputs: {
            height: Number(this.inputs.height),
            weight: Number(this.inputs.weight),
            age: Number(this.inputs.age),
          },
          // The customer was shown the data-use notice and proceeded.
          data_use_notice_ack: true,
          notice_version: NOTICE_VERSION,
        }

        const data = await api.complete(payload)
        this.saved = true
        this.saveMessage = data.message || 'Saved.'
        return data
      } catch (err) {
        this.error = err.message || 'Could not save your profile.'
        throw err
      } finally {
        this.saving = false
      }
    },
  },
})
