from ursina import *
from player import Player
from enemy import Enemy
from environment import Environment  # Nouveau décor
import math
from random import uniform

menu_music = None
click_sound = None


def distance_xz(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.z - b.z) ** 2)


class Game(Entity):
    def __init__(self, mode='training'):
        super().__init__()

        if menu_music:
            menu_music.stop()

        DirectionalLight(shadows=True, rotation=(45, -45, 0))
        AmbientLight(color=color.rgba(200, 200, 200, 0.6))

        self.mode = mode
        mouse.locked = True

        self.environment = Environment(parent=self)
        self.ground = self.environment.get_ground()

        self.players = []
        self.enemies = []

        self.score_p1 = 0
        self.score_p2 = 0
        self.current_wave = 0
        self.enemies_remaining_in_wave = 0
        self.enemies_to_spawn_this_wave = 0
        self.base_enemy_count = 3
        self.boss_wave_interval = 5
        self.min_spawn_distance = 25

        self.ui_parent = Entity(parent=camera.ui)
        self.wave_text = Text(parent=self.ui_parent, text="Vague: 0", x=0, y=0.45, origin=(0, 0.5), color=color.yellow, background=True, scale=1.5)

        if self.mode == 'training':
            self.setup_training()
            self.start_new_wave()
        elif self.mode == 'multi':
            self.setup_multiplayer()

    def setup_training(self):
        self.score_text_p1 = Text(parent=self.ui_parent, text="Score: 0", x=-0.45, y=0.45, origin=(-0.5, 0.5), color=color.white, background=True)
        self.health_text_p1 = Text(parent=self.ui_parent, text="Vie: 100", x=-0.45, y=0.40, origin=(-0.5, 0.5), color=color.white, background=True)
        player = Player(parent=self, position=(0, 0.9, 0), name="Joueur 1", camera_to_control=camera, ground_entity=self.ground)
        self.players.append(player)

    def setup_multiplayer(self):
        second_camera = duplicate(camera)
        camera.parent = None
        second_camera.parent = None

        self.score_text_p1 = Text(parent=camera.ui, text="Score J1: 0", x=-0.45, y=0.45, origin=(-0.5, 0.5), color=color.white, background=True)
        self.health_text_p1 = Text(parent=camera.ui, text="Vie J1: 100", x=-0.45, y=0.40, origin=(-0.5, 0.5), color=color.white, background=True)

        self.score_text_p2 = Text(parent=second_camera.ui, text="Score J2: 0", x=0.45, y=0.45, origin=(0.5, 0.5), color=color.white, background=True)
        self.health_text_p2 = Text(parent=second_camera.ui, text="Vie J2: 100", x=0.45, y=0.40, origin=(0.5, 0.5), color=color.white, background=True)

        player1 = Player(parent=self, position=(-5, 0.9, 0), name="Joueur 1", controls="zqsd", camera_to_control=camera, ground_entity=self.ground)
        camera.viewport = (0, 0, 0.5, 1)
        self.players.append(player1)

        player2 = Player(parent=self, position=(5, 0.9, 0), name="Joueur 2", controls="arrows", color=color.azure, camera_to_control=second_camera, ground_entity=self.ground)
        second_camera.viewport = (0.5, 0, 0.5, 1)
        self.players.append(player2)

        player1.on_player_hit = self.on_multi_player_hit
        player2.on_player_hit = self.on_multi_player_hit

    def on_multi_player_hit(self, shooter, target):
        if shooter.name == "Joueur 1":
            self.score_p1 += 10
        else:
            self.score_p2 += 10

    def start_new_wave(self):
        self.current_wave += 1
        self.wave_text.text = f"Vague: {self.current_wave}"
        for e in self.enemies:
            destroy(e)
        self.enemies.clear()

        num_enemies = self.base_enemy_count + (self.current_wave - 1) * 2
        speed_mult = 1 + (self.current_wave - 1) * 0.1
        health_mult = 1 + (self.current_wave - 1) * 0.15
        is_boss_wave = (self.current_wave % self.boss_wave_interval == 0)

        if is_boss_wave:
            print(f"--- VAGUE DE BOSS {self.current_wave} ---")
            self.enemies_to_spawn_this_wave = 2
            self.enemies_remaining_in_wave = 2
            self.spawn_enemy_at_distance(speed=3.5 * speed_mult, health=500 * health_mult, scale=(2.5, 3.5, 2.5), color=color.red, is_boss=True)
        else:
            self.enemies_to_spawn_this_wave = num_enemies
            self.enemies_remaining_in_wave = num_enemies
            for _ in range(num_enemies):
                self.spawn_enemy_at_distance(speed=2.5 * speed_mult, health=100 * health_mult, is_boss=False)

    def spawn_enemy_at_distance(self, **kwargs):
        for _ in range(50):
            x_pos = uniform(-45, 45)
            z_pos = uniform(-45, 45)
            proposed_pos = Vec3(x_pos, 0.9, z_pos)

            too_close_to_player = any(distance_xz(player.position, proposed_pos) < self.min_spawn_distance for player in self.players)
            if too_close_to_player:
                continue

            too_close_to_enemy = any(distance_xz(enemy.position, proposed_pos) < 5 for enemy in self.enemies)
            if too_close_to_enemy:
                continue

            inside_building = False
            for b in self.environment.buildings:
                dx = abs(proposed_pos.x - b.position.x)
                dz = abs(proposed_pos.z - b.position.z)
                if dx < (b.scale.x / 2) and dz < (b.scale.z / 2):
                    inside_building = True
                    break
            if inside_building:
                continue

            enemy = Enemy(parent=self, position=proposed_pos, player_to_chase=self.players[0], **kwargs)
            enemy.on_death_callback = self.on_enemy_death
            self.enemies.append(enemy)
            return

        print("Could not find a suitable spawn position for enemy after many attempts.")

    def on_enemy_death(self, enemy):
        self.enemies_remaining_in_wave -= 1
        print(f"Ennemi tué. Restants : {self.enemies_remaining_in_wave}")
        self.score_p1 += 100 if enemy.is_boss else 20
        if self.enemies_remaining_in_wave <= 0 and self.mode == 'training':
            invoke(self.start_new_wave, delay=3)

    def update(self):
        self.update_ui()
        if not self.players:
            return
        if self.mode == 'training' and self.players[0].health <= 0:
            self.game_over("GAME OVER")
        elif self.mode == 'multi' and len(self.players) == 2:
            if self.players[0].health <= 0:
                self.game_over("Le Joueur 2 gagne !")
            elif self.players[1].health <= 0:
                self.game_over("Le Joueur 1 gagne !")

    def update_ui(self):
        if not self.players:
            return
        if self.mode == 'training':
            self.score_text_p1.text = f"Score: {self.score_p1}"
            self.health_text_p1.text = f"Vie: {self.players[0].health}"
        elif self.mode == 'multi':
            self.score_text_p1.text = f"Score J1: {self.score_p1}"
            self.health_text_p1.text = f"Vie J1: {self.players[0].health}"
            self.score_text_p2.text = f"Score J2: {self.score_p2}"
            self.health_text_p2.text = f"Vie J2: {self.players[1].health}"

    def game_over(self, message):
        mouse.locked = False
        for p in self.players:
            try: p.disable()
            except: pass
        for e in self.enemies:
            try: destroy(e)
            except: pass
        self.enemies.clear()
        self.players.clear()
        for b in scene.entities:
            if hasattr(b, 'tag') and b.tag == 'bullet':
                destroy(b)
        for e in scene.entities:
            if hasattr(e, 'tag') and e.tag in ['player_ui', 'hud']:
                destroy(e)
        for ui in [getattr(self, 'wave_text', None), getattr(self, 'score_text_p1', None), getattr(self, 'health_text_p1', None), getattr(self, 'score_text_p2', None), getattr(self, 'health_text_p2', None)]:
            if ui: destroy(ui)
        if hasattr(self, 'gameover_menu'):
            destroy(self.gameover_menu)

        self.gameover_menu = Entity(parent=camera.ui)
        gang_font = 'assets/fonts/Grovestreet-demo.ttf'
        Entity(parent=self.gameover_menu, model='quad', texture='assets/textures/menu.jpg', scale=(2, 1.5), z=1, color=color.rgba(10, 10, 10, 220))
        Entity(parent=self.gameover_menu, model='quad', texture='assets/textures/background.jpg', scale=(2, 1.5), z=0.5, color=color.rgba(200, 0, 0, 20))
        Text(parent=self.gameover_menu, text=message, origin=(0, 0), scale=3, font=gang_font, color=color.orange, y=0.25, background=True, background_color=color.rgba(0, 0, 0, 120), background_padding=(0.4, 0.2))
        if self.mode == 'training':
            Text(parent=self.gameover_menu, text=f"Score final : {self.score_p1}", origin=(0, 0), scale=2, font=gang_font, y=0.05, color=color.white)

        def create_gameover_button(y, text, action):
            btn = Button(parent=self.gameover_menu, y=y, text=text, scale=(0.7, 0.12), text_font=gang_font, color=color.clear, highlight_color=color.clear, pressed_color=color.rgba(200, 0, 0, 220))
            btn.text_entity.font = gang_font
            btn.text_entity.scale = 4.2
            btn.text_entity.origin = (0, 0)
            btn.text_entity.color = color.rgba(0, 0, 0, 0)
            btn.hovered = False
            btn.original_scale = btn.scale
            btn.update = lambda: setattr(btn.text_entity, 'color', lerp(btn.text_entity.color, color.white if btn.hovered else color.rgba(0, 0, 0, 0), time.dt * 10))
            btn.on_mouse_enter = lambda: setattr(btn, 'hovered', True)
            btn.on_mouse_exit = lambda: setattr(btn, 'hovered', False)
            btn.on_click = lambda: (click_sound.play(), action())
            return btn

        def clean_restart():
            for e in scene.entities:
                if e != camera and e != camera.ui:
                    try: destroy(e)
                    except: pass
            invoke(lambda: Game(mode=self.mode), delay=0.1)

        create_gameover_button(-0.15, "REJOUER", lambda: (destroy(self.gameover_menu), clean_restart()))
        create_gameover_button(-0.32, "MENU PRINCIPAL", lambda: (destroy(self.gameover_menu), main_menu()))


def main_menu():
    global menu_music, click_sound

    if menu_music:
        menu_music.stop()
    menu_music = Audio('assets/sounds/menu.wav', loop=True, autoplay=True)

    if not click_sound:
        click_sound = Audio('assets/sounds/clic.wav', autoplay=False)

    mouse.locked = False
    camera.parent = scene
    camera.position = (0, 0, -10)
    camera.rotation = (0, 0, 0)
    camera.viewport = (0, 0, 1, 1)

    bg = Entity(parent=camera.ui, model='quad', texture='assets/textures/menu.jpg', scale=(2, 1.5), z=1, color=color.rgba(10, 10, 10, 220))
    graffiti = Entity(parent=camera.ui, model='quad', texture='assets/textures/menu.jpg', scale=(2, 1.5), z=0.5, color=color.rgba(200, 0, 0, 20))
    menu_parent = Entity(parent=camera.ui)

    gang_font = 'assets/fonts/Grovestreet-demo.ttf'
    Text("DAHALO BATTLE", parent=menu_parent, y=0.25, scale=4, font=gang_font, color=color.rgb(200, 0, 0), origin=(0, 0.5), background=True, background_color=color.rgba(0, 0, 0, 120), background_padding=(0.5, 0.3))
    Entity(parent=menu_parent, model='quad', color=color.rgb(200, 0, 0), scale=(0.6, 0.01), y=0.15, origin=(0, 0.5))

    def create_button(y, text, callback):
        btn = Button(parent=menu_parent, y=y, text=text, scale=(0.8, 0.24), text_font=gang_font, color=color.clear, highlight_color=color.clear, pressed_color=color.rgba(200, 0, 0, 220))
        btn.text_entity.font = gang_font
        btn.text_entity.scale = 4.5
        btn.text_entity.origin = (0, 0)
        btn.text_entity.color = color.rgba(0, 0, 0, 0)
        btn.hovered = False
        btn.original_scale = btn.scale
        btn.update = lambda: setattr(btn.text_entity, 'color', lerp(btn.text_entity.color, color.white if btn.hovered else color.rgba(0, 0, 0, 0), time.dt * 12))
        btn.on_mouse_enter = lambda: (setattr(btn, 'hovered', True), setattr(btn, 'scale', btn.original_scale * 1.08))
        btn.on_mouse_exit = lambda: (setattr(btn, 'hovered', False), setattr(btn, 'scale', btn.original_scale))
        btn.on_click = lambda: (click_sound.play(), callback())
        return btn

    create_button(0, "MISSION", lambda: launch_game('training'))
    create_button(-0.15, "DUEL GAME", lambda: launch_game('multi'))
    create_button(-0.3, "QUITTER", application.quit)

    Text("© 2025 DAHALO GAME", parent=menu_parent, y=-0.42, scale=1.3, color=color.rgba(150, 150, 150, 120), origin=(0, 0.5), font=gang_font)

    def launch_game(mode):
        destroy(menu_parent)
        destroy(bg)
        destroy(graffiti)
        invoke(lambda: Game(mode=mode), delay=0.1)


if __name__ == '__main__':
    app = Ursina()
    window.title = 'DAHALO BATTLE'
    window.borderless = True
    window.fullscreen = True
    window.exit_button.visible = False
    main_menu()
    app.run()
