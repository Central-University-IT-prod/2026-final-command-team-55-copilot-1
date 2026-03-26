<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import InputText from 'primevue/inputtext'
import Password from 'primevue/password'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { useAuth } from '@/composables/useAuth'

const router = useRouter()
const { login, isLoading, error } = useAuth()

const email = ref('')
const password = ref('')
const rememberMe = ref(false)

async function handleSubmit(): Promise<void> {
  error.value = null

  const success = await login(email.value, password.value)

  if (success) {
    router.push('/chat')
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-background" />
    
    <div class="auth-container">
      <!-- Brand -->
      <div class="auth-brand">
        <div class="brand-icon">
          <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M12 2L2 7L12 12L22 7L12 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2 17L12 22L22 17" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            <path d="M2 12L12 17L22 12" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <span class="brand-text">Prod Copilot</span>
      </div>

      <!-- Card -->
      <div class="auth-card">
        <div class="auth-header">
          <h1 class="auth-title">Welcome back</h1>
          <p class="auth-subtitle">Sign in to your account</p>
        </div>

        <form class="auth-form" @submit.prevent="handleSubmit">
          <Message
            v-if="error"
            severity="error"
            :closable="false"
            class="auth-error"
          >
            {{ error }}
          </Message>

          <div class="form-field">
            <label for="email" class="field-label">Email</label>
            <InputText
              id="email"
              v-model="email"
              type="email"
              placeholder="Enter your email"
              class="field-input"
              :disabled="isLoading"
              required
              autofocus
            />
          </div>

          <div class="form-field">
            <label for="password" class="field-label">Password</label>
            <Password
              id="password"
              v-model="password"
              placeholder="Enter your password"
              class="field-input"
              :feedback="false"
              :disabled="isLoading"
              toggleMask
              required
              @keyup.enter="handleSubmit"
            />
          </div>

          <div class="form-options">
            <div class="remember-me">
              <input
                id="remember"
                v-model="rememberMe"
                type="checkbox"
                class="checkbox-input"
              />
              <label for="remember" class="checkbox-label">Remember me</label>
            </div>
            <a href="#" class="forgot-link" @click.prevent>Forgot password?</a>
          </div>

          <Button
            type="submit"
            :loading="isLoading"
            :disabled="isLoading || !email || !password"
            class="submit-button"
            label="Sign In"
          />
        </form>

        <div class="auth-footer">
          <span class="footer-text">Don't have an account?</span>
          <router-link to="/register" class="footer-link">Create one</router-link>
        </div>
      </div>

      <!-- Demo hint -->
      <p class="demo-hint">
        <i class="pi pi-info-circle"></i>
        Demo: any email with 3+ char password works
      </p>
    </div>
  </div>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  padding: 1rem;
  background-color: var(--color-bg, #ffffff);
}

/* Animated gradient background */
.auth-background {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 0;
  background: 
    radial-gradient(ellipse at 10% 20%, var(--color-accent-light) 0%, transparent 50%),
    radial-gradient(ellipse at 90% 80%, var(--color-accent-light) 0%, transparent 50%),
    radial-gradient(ellipse at 50% 50%, var(--color-accent-light) 0%, transparent 70%);
  animation: gradientShift 15s ease-in-out infinite;
}

@keyframes gradientShift {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.8; transform: scale(1.1); }
}

/* Container */
.auth-container {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 400px;
  animation: fadeInUp 0.5s ease-out;
}

@keyframes fadeInUp {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Brand */
.auth-brand {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

.brand-icon {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-accent, #1a73e8);
}

.brand-icon svg {
  width: 100%;
  height: 100%;
}

.brand-text {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--color-text-primary, #202124);
  letter-spacing: -0.02em;
}

/* Card */
.auth-card {
  background: var(--color-bg, #ffffff);
  border-radius: var(--radius-xl, 16px);
  border: 1px solid var(--color-border, #e0e0e0);
  box-shadow: var(--shadow-lg, 0 4px 20px rgba(0, 0, 0, 0.08));
  padding: 2rem;
  transition: all 0.3s ease;
}

.auth-header {
  text-align: center;
  margin-bottom: 1.5rem;
}

.auth-title {
  font-size: 1.5rem;
  font-weight: 600;
  color: var(--color-text-primary, #202124);
  margin: 0 0 0.25rem 0;
}

.auth-subtitle {
  font-size: 0.875rem;
  color: var(--color-text-secondary, #5f6368);
  margin: 0;
}

/* Form */
.auth-form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.auth-error {
  margin: 0;
  border-radius: var(--radius-md, 8px);
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.field-label {
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--color-text-primary, #202124);
}

.field-input {
  width: 100%;
}

.field-input :deep(.p-inputtext),
.field-input :deep(.p-password-input) {
  width: 100%;
  padding: 0.625rem 0.875rem;
  font-size: 0.9375rem;
  color: var(--color-text-primary, #202124);
  background: var(--color-bg, #ffffff);
  border: 1px solid var(--color-border, #e0e0e0);
  border-radius: var(--radius-md, 8px);
  transition: all 0.2s ease;
}

.field-input :deep(.p-inputtext:hover),
.field-input :deep(.p-password-input:hover) {
  border-color: var(--color-accent, #1a73e8);
}

.field-input :deep(.p-inputtext:focus),
.field-input :deep(.p-password-input:focus) {
  outline: none;
  border-color: var(--color-accent, #1a73e8);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.field-input :deep(.p-inputtext::placeholder),
.field-input :deep(.p-password-input::placeholder) {
  color: var(--color-text-tertiary, #80868b);
}

.field-input :deep(.p-password-toggle) {
  color: var(--color-text-secondary, #5f6368);
  transition: color 0.2s ease;
}

.field-input :deep(.p-password-toggle:hover) {
  color: var(--color-text-primary, #202124);
}

/* Options */
.form-options {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
  margin-top: -0.25rem;
}

.remember-me {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.checkbox-input {
  width: 1rem;
  height: 1rem;
  border: 1px solid var(--color-border, #e0e0e0);
  border-radius: 4px;
  background: var(--color-bg, #ffffff);
  cursor: pointer;
  accent-color: var(--color-accent, #1a73e8);
}

.checkbox-label {
  font-size: 0.8125rem;
  color: var(--color-text-secondary, #5f6368);
  cursor: pointer;
  user-select: none;
}

.forgot-link {
  font-size: 0.8125rem;
  color: var(--color-accent, #1a73e8);
  text-decoration: none;
  font-weight: 500;
  transition: all 0.2s ease;
}

.forgot-link:hover {
  text-decoration: underline;
}

/* Submit Button */
.submit-button {
  width: 100%;
  margin-top: 0.5rem;
  padding: 0.75rem 1rem;
  font-size: 0.9375rem;
  font-weight: 600;
  color: var(--color-bg);
  background: var(--color-accent, #1a73e8);
  border: none;
  border-radius: var(--radius-md, 8px);
  cursor: pointer;
  transition: all 0.2s ease;
}

.submit-button:hover:not(:disabled) {
  background: var(--color-accent-hover, #1557b0);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px color-mix(in srgb, var(--color-accent) 30%, transparent);
}

.submit-button:active:not(:disabled) {
  transform: translateY(0);
}

.submit-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Footer */
.auth-footer {
  text-align: center;
  margin-top: 1.25rem;
  padding-top: 1.25rem;
  border-top: 1px solid var(--color-border-light, #eeeeee);
}

.footer-text {
  font-size: 0.875rem;
  color: var(--color-text-secondary, #5f6368);
}

.footer-link {
  font-size: 0.875rem;
  color: var(--color-accent, #1a73e8);
  text-decoration: none;
  font-weight: 500;
  margin-left: 0.25rem;
  transition: all 0.2s ease;
}

.footer-link:hover {
  text-decoration: underline;
}

/* Demo hint */
.demo-hint {
  text-align: center;
  margin-top: 1.25rem;
  font-size: 0.75rem;
  color: var(--color-text-tertiary, #80868b);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
}

.demo-hint i {
  font-size: 0.875rem;
}

/* Dark theme adjustments */
[data-theme="dark"] .auth-page {
  background-color: var(--color-bg, #1a1a1a);
}

[data-theme="dark"] .auth-background {
  background: 
    radial-gradient(ellipse at 10% 20%, rgba(138, 180, 248, 0.1) 0%, transparent 50%),
    radial-gradient(ellipse at 90% 80%, rgba(138, 180, 248, 0.06) 0%, transparent 50%),
    radial-gradient(ellipse at 50% 50%, rgba(138, 180, 248, 0.03) 0%, transparent 70%);
}

[data-theme="dark"] .auth-card {
  background: var(--color-bg-secondary, #242424);
  border-color: var(--color-border, #3c4043);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
}

[data-theme="dark"] .brand-text {
  color: var(--color-text-primary, #e8eaed);
}

[data-theme="dark"] .auth-title {
  color: var(--color-text-primary, #e8eaed);
}

[data-theme="dark"] .auth-subtitle {
  color: var(--color-text-secondary, #9aa0a6);
}

[data-theme="dark"] .field-label {
  color: var(--color-text-primary, #e8eaed);
}

[data-theme="dark"] .field-input :deep(.p-inputtext),
[data-theme="dark"] .field-input :deep(.p-password-input) {
  background: var(--color-bg, #1a1a1a);
  border-color: var(--color-border, #3c4043);
  color: var(--color-text-primary, #e8eaed);
}

[data-theme="dark"] .field-input :deep(.p-inputtext::placeholder),
[data-theme="dark"] .field-input :deep(.p-password-input::placeholder) {
  color: var(--color-text-tertiary, #6b7280);
}

[data-theme="dark"] .checkbox-input {
  background: var(--color-bg, #1a1a1a);
  border-color: var(--color-border, #3c4043);
}

[data-theme="dark"] .checkbox-label {
  color: var(--color-text-secondary, #9aa0a6);
}

[data-theme="dark"] .auth-footer {
  border-color: var(--color-border, #3c4043);
}

/* Responsive */
@media (max-width: 480px) {
  .auth-page {
    padding: 0.75rem;
  }
  
  .auth-card {
    padding: 1.5rem;
  }
  
  .auth-title {
    font-size: 1.375rem;
  }
  
  .form-options {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.75rem;
  }
}

/* Reduced motion */
@media (prefers-reduced-motion: reduce) {
  .auth-container,
  .auth-background {
    animation: none;
  }
  
  .auth-card,
  .submit-button,
  .field-input :deep(.p-inputtext) {
    transition: none;
  }
}
</style>
