<script setup>
/**
 * AppHeader — cabeçalho do site (logo + links + área do usuário)
 *
 * COMO USAR (na página):
 *
 *   import AppHeader from '@/components/shared/AppHeader.vue'
 *
 *   <AppHeader />
 *
 * O usuário exibido vem da sessão de login (useAuthStore): logado mostra avatar,
 * nome e perfil; visitante mostra "Entrar" e "Cadastrar-se".
 *
 * PROPS
 *   user  Object | null  (opcional, legado) { name, role }. Só é usado para trocar o
 *         nome exibido de quem está logado; nunca faz um visitante parecer logado.
 *
 * EVENTOS
 *   @logout  disparado DEPOIS que o próprio componente encerrou a sessão (avisa o
 *            servidor, limpa o token salvo) e levou o usuário para a página inicial.
 *
 * O QUE JÁ VEM DEFINIDO AQUI DENTRO (edite os arrays abaixo para mudar)
 *   links  navegação central: Como Funciona (/como-funciona), Sobre Nós (/sobre-nos),
 *          Ouvidoria (/ouvidoria). O link da página atual fica sublinhado.
 *   items  menu do usuário: Minha Conta e Agendamentos (destino conforme o perfil:
 *          conta e agendamentos do paciente, ou conta e dashboard do profissional),
 *          separador e Sair (vermelho, dispara @logout).
 *          Cada item aceita { label, to, icon, action, danger } ou { separator: true }
 *            to      rota do vue-router (navega com router.push)
 *            icon    caminho "d" de um SVG 24x24 de contorno
 *            action  'logout' encerra a sessão e dispara o evento @logout
 *            danger  true deixa o item vermelho
 *   Visitante: "Entrar" -> /login e "Cadastrar-se" -> /cadastro. O logo leva para "/".
 *
 * COMPORTAMENTO DO MENU
 *   Abre ao passar o mouse ou ao focar com o teclado (Tab) e fecha 150 ms depois de
 *   sair, para dar tempo de o mouse chegar no dropdown. Clicar em um item fecha o menu.
 *
 * DEPENDÊNCIAS
 *   - vue-router com as rotas acima registradas
 *   - @/components/shared/UserAvatar.vue (avatar com iniciais)
 *   - @/assets/logo-simple-mark.png (o arquivo precisa existir com esse nome)
 *   - Tailwind CSS
 */

import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import UserAvatar from '@/components/shared/UserAvatar.vue'
import { useAuthStore } from '@/stores/auth'
import logo from '@/assets/logo-simple-mark.png'

// user = null -> visitante | { name, role } -> logado
const props = defineProps({
  user: { type: Object, default: null },
})

const emit = defineEmits(['logout'])

const router = useRouter()
const auth = useAuthStore()
const mobileNavOpen = ref(false)

// Quem aparece no cabeçalho: sempre a sessão real
const user = computed(() => {
  if (!auth.logado) return null
  const daSessao = auth.usuarioHeader
  return props.user?.name ? { ...daSessao, name: props.user.name } : daSessao
})

// ---- Links de navegação ----
const links = [
  { label: 'Como Funciona', to: '/como-funciona' },
  { label: 'Sobre Nós', to: '/sobre-nos' },
  { label: 'Ouvidoria', to: '/ouvidoria' },
]

// ---- Menu do usuário (abre ao passar o mouse) ----
const open = ref(false)
let closeTimer = null

// Pequeno atraso ao sair com o mouse, para dar tempo de chegar no dropdown
function show() {
  clearTimeout(closeTimer)
  open.value = true
}

function hide() {
  closeTimer = setTimeout(() => (open.value = false), 150)
}

// Destino de cada item conforme o perfil logado (sem rota própria, fica o caminho padrão)
const ROTAS_POR_PERFIL = {
  paciente: { conta: { name: 'geranciarContaDoPaciente' }, agendamentos: { name: 'meusAgendamentos' } },
  profissional: {
    conta: { name: 'gerenciarContaDoProfissional' },
    agendamentos: { name: 'dashboardDoProfissional' },
  },
  administrador: {
    conta: { name: 'gerenciarContaDoAdministrador' },
    agendamentos: { name: 'validacaoDeProfissionais' },
  },
}
const rotas = computed(() => ROTAS_POR_PERFIL[auth.perfil] ?? { conta: { name: 'home' }, agendamentos: { name: 'home' } })

const items = computed(() => [
  {
    label: 'Minha Conta',
    to: rotas.value.conta,
    icon: 'M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.5 20.118a7.5 7.5 0 0 1 15 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.5-1.632Z',
  },
  {
    label: 'Agendamentos',
    to: rotas.value.agendamentos,
    icon: 'M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5',
  },
  // Só o paciente marca consultas
  ...(auth.perfil === 'paciente'
    ? [{ label: 'Agendar Consulta', to: { name: 'agendamento' }, icon: 'M12 4.5v15m7.5-7.5h-15' }]
    : []),
  { separator: true },
  {
    label: 'Sair',
    action: 'logout',
    danger: true,
    icon: 'M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15m3 0 3-3m0 0-3-3m3 3H9',
  },
])

async function sair() {
  await auth.logout()
  await router.replace({ name: 'home' })
  emit('logout')
}

function onSelect(item) {
  open.value = false
  if (item.action === 'logout') sair()
  else if (item.to) router.push(item.to)
}
</script>

<template>
  <header class="w-full bg-[#f8faff]">
    <div
      class="mx-auto flex min-h-20 max-w-500 flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3 sm:px-6 lg:min-h-32 lg:flex-nowrap lg:gap-8 lg:px-12 lg:py-0"
    >
      <!-- Logo -->
      <RouterLink
        to="/"
        class="inline-flex items-center"
        aria-label="Simple Mark - Página inicial"
      >
        <img :src="logo" alt="Simple Mark" class="block h-14 w-auto lg:h-18 lg:pl-10" />
      </RouterLink>

      <!-- Links -->
      <nav class="hidden items-center gap-2 lg:flex xl:gap-5" aria-label="Navegação principal">
        <RouterLink
          v-for="link in links"
          :key="link.label"
          :to="link.to"
          class="rounded-lg px-2 py-2 text-sm font-semibold text-[#0b2f5b] transition-colors hover:opacity-70 xl:px-4 xl:text-[15px]"
          active-class="bg-[#e1e8fb]"
        >
          {{ link.label }}
        </RouterLink>
      </nav>

      <!-- Logado: avatar + dropdown -->
      <div
        v-if="user"
        class="relative"
        @mouseenter="show"
        @mouseleave="hide"
        @focusin="show"
        @focusout="hide"
      >
        <button
          type="button"
          class="flex cursor-pointer items-center gap-3 text-left"
          aria-haspopup="menu"
          :aria-expanded="open"
        >
          <UserAvatar :name="user.name" class="size-12 text-sm font-bold" />

          <span class="hidden flex-col leading-tight sm:flex">
            <span class="text-[15px] font-bold text-[#0b2f5b]">{{ user.name }}</span>
            <span class="text-xs text-gray-500">{{ user.role }}</span>
          </span>

          <svg
            class="size-3 text-[#0b2f5b] transition-transform duration-200"
            :class="{ 'rotate-180': open }"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            stroke-width="3"
            stroke="currentColor"
            aria-hidden="true"
          >
            <path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" />
          </svg>
        </button>

        <Transition
          enter-active-class="transition duration-150"
          leave-active-class="transition duration-150"
          enter-from-class="-translate-y-1 opacity-0"
          leave-to-class="-translate-y-1 opacity-0"
        >
          <ul
            v-if="open"
            class="absolute right-0 top-full z-50 mt-1 min-w-52 rounded-xl bg-white py-2 shadow-[0_8px_24px_rgba(11,47,91,0.12)]"
            role="menu"
          >
            <template v-for="(item, index) in items" :key="index">
              <li v-if="item.separator" class="my-1.5 h-px bg-gray-200" role="separator" />

              <li v-else role="none">
                <button
                  type="button"
                  role="menuitem"
                  class="flex w-full cursor-pointer items-center gap-3 px-5 py-3 text-left text-[15px] transition-colors"
                  :class="
                    item.danger
                      ? 'text-red-700 hover:bg-red-50'
                      : 'text-gray-800 hover:bg-[#f3f6fb]'
                  "
                  @click="onSelect(item)"
                >
                  <svg
                    class="size-5"
                    xmlns="http://www.w3.org/2000/svg"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke-width="1.5"
                    stroke="currentColor"
                    aria-hidden="true"
                  >
                    <path stroke-linecap="round" stroke-linejoin="round" :d="item.icon" />
                  </svg>
                  <span>{{ item.label }}</span>
                </button>
              </li>
            </template>
          </ul>
        </Transition>
      </div>

      <!-- Visitante: Entrar / Cadastrar-se -->
      <div v-else class="hidden items-center gap-4 lg:flex xl:gap-8">
        <RouterLink
          to="/login"
          class="text-sm font-semibold text-[#0b2f5b] transition-opacity hover:opacity-70"
        >
          Entrar
        </RouterLink>

        <RouterLink
          to="/cadastro"
          class="rounded-lg bg-[#042d5c] px-6 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#0b3f7a]"
        >
          Cadastrar-se
        </RouterLink>
      </div>

      <button
        type="button"
        class="flex size-10 cursor-pointer items-center justify-center rounded-lg border border-[#dce5ed] text-[#0b2f5b] lg:hidden"
        :aria-expanded="mobileNavOpen"
        aria-controls="mobile-site-navigation"
        :aria-label="mobileNavOpen ? 'Fechar menu' : 'Abrir menu'"
        @click="mobileNavOpen = !mobileNavOpen"
      >
        <svg
          class="size-5"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          stroke-width="2"
          stroke="currentColor"
          aria-hidden="true"
        >
          <path
            v-if="mobileNavOpen"
            stroke-linecap="round"
            stroke-linejoin="round"
            d="M6 18 18 6M6 6l12 12"
          />
          <path
            v-else
            stroke-linecap="round"
            stroke-linejoin="round"
            d="M4 6h16M4 12h16M4 18h16"
          />
        </svg>
      </button>

      <nav
        v-if="mobileNavOpen"
        id="mobile-site-navigation"
        class="basis-full border-t border-[#e5eaf2] pt-3 lg:hidden"
        aria-label="Navegação principal"
      >
        <RouterLink
          v-for="link in links"
          :key="link.label"
          :to="link.to"
          class="block rounded-lg px-3 py-2.5 text-sm font-semibold text-[#0b2f5b] hover:bg-[#e1e8fb]"
          @click="mobileNavOpen = false"
        >
          {{ link.label }}
        </RouterLink>
        <div v-if="!user" class="mt-2 flex gap-3 border-t border-[#e5eaf2] pt-3">
          <RouterLink
            to="/login"
            class="flex-1 rounded-lg px-3 py-2.5 text-center text-sm font-semibold text-[#0b2f5b] hover:bg-[#e1e8fb]"
            @click="mobileNavOpen = false"
          >
            Entrar
          </RouterLink>
          <RouterLink
            to="/cadastro"
            class="flex-1 rounded-lg bg-[#042d5c] px-3 py-2.5 text-center text-sm font-semibold text-white hover:bg-[#0b3f7a]"
            @click="mobileNavOpen = false"
          >
            Cadastrar-se
          </RouterLink>
        </div>
      </nav>
    </div>
  </header>
</template>