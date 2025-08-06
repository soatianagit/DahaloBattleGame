from ursina import *
import time
import random
from math import sin, cos


class Player(Entity):
    def __init__(self, position=(0, 0, 0), controls="zqsd", camera_to_control=None, ground_entity=None, **kwargs):
        self.normal_height = 1.8
        self.crouch_height = 0.9
        self.height = self.normal_height

        super().__init__(position=position, model='cube', scale_y=self.height, origin_y=-.5, visible=False, collider='box', **kwargs)

        self.ground_entity = ground_entity

        self.camera_pivot = Entity(parent=self, y=self.height * 0.9)
        self.camera = camera_to_control
        if self.camera:
            self.camera.parent = self.camera_pivot
            self.camera.position = (0, 0, 0)
            self.camera.rotation = (0, 0, 0)
            self.camera.fov = 90

        self.controls = controls
        self.walk_speed = 5
        self.sprint_speed = 10
        self.slide_speed_boost = 15
        self.speed = self.walk_speed
        self.jump_force = 8
        self.gravity_strength = 20
        self.grounded = False
        self.mouse_sensitivity = Vec2(1500, 1500)
        self.velocity_y = 0
        self.health = 100
        self.is_crouching = False
        self.is_sliding = False
        self.slide_duration = 0.8
        self.slide_deceleration_rate = 3
        self.stop_slide_task = None

        self.jump_buffer_time = 0.15
        self.jump_buffer = 0
        self.coyote_time = 0.15
        self.coyote_timer = 0

        self.shoot_cooldown = 0.15
        self.last_shot = 0
        self.max_ammo = 50
        self.current_ammo = self.max_ammo
        self.is_reloading = False
        self.reload_duration = 3.0

        self.gun = Entity(
            parent=camera,  # Parent à la caméra pour un effet FPS
            model='assets/models/gun.glb',
            position=(0.5, -0.5, 1),
            rotation=(0, 90, -10),
            scale=0.3,
            texture=None,
            eternal=True
        )

        self.gun.enabled = True
        self.original_gun_position = self.gun.position
        self.original_gun_rotation = self.gun.rotation

        self.is_aiming = False
        self.ads_position = Vec3(0, -0.25, 1)
        self.ads_fov = 70
        self.normal_fov = 90

        self.shot_sound = Audio('assets/sounds/shoot.wav', loop=False, autoplay=False, volume=0.5)
        self.reload_sound = Audio('assets/sounds/reload.wav', loop=False, autoplay=False, volume=0.7)
        self.impact_sound = Audio('assets/sounds/impact.wav', loop=False, autoplay=False, volume=0.5)

        self.crosshair = Entity(parent=camera.ui, model=Circle(12, mode='line', thickness=2), color=color.lime, scale=0.025, z=-1, tag='hud')
        self.ammo_text = Text(parent=camera.ui, text=f"{self.current_ammo} / {self.max_ammo}", origin=(0.5, -0.5), position=(0.85, -0.4), scale=1.5, background=True, tag='hud')

        self.on_player_hit = None
        self.game_over = False

        if 'color' in kwargs:
            self.gun.color = kwargs['color']

    @property
    def remap(self):
        if self.controls == "zqsd":
            return {'z': 'w', 'q': 'a', 's': 's', 'd': 'd', 'space': 'space', 'sprint': 'left shift', 'crouch': 'left control', 'reload': 'r'}
        else:
            return {'z': 'up arrow', 'q': 'left arrow', 's': 'down arrow', 'd': 'right arrow', 'space': 'right shift', 'sprint': 'right shift', 'crouch': 'right control', 'reload': 'keypad 0'}

    def set_game_over(self, is_over=True):
        self.game_over = is_over
        if is_over:
            self.crosshair.disable()
            self.ammo_text.disable()
        else:
            self.crosshair.enable()
            self.ammo_text.enable()

    def update(self):
        if self.game_over:
            return

        self.jump_buffer -= time.dt
        self.coyote_timer -= time.dt

        self.rotation_y += mouse.velocity[0] * self.mouse_sensitivity.x * time.dt
        self.camera_pivot.rotation_x -= mouse.velocity[1] * self.mouse_sensitivity.y * time.dt
        self.camera_pivot.rotation_x = clamp(self.camera_pivot.rotation_x, -90, 90)

        if held_keys[self.remap['sprint']] and not self.is_crouching and not self.is_sliding and self.grounded:
            self.speed = self.sprint_speed
        elif not self.is_sliding and not self.is_crouching:
            self.speed = self.walk_speed

        move_direction = Vec3(held_keys[self.remap['d']] - held_keys[self.remap['q']],
                              0,
                              held_keys[self.remap['z']] - held_keys[self.remap['s']]).normalized()

        if self.is_sliding:
            self.speed = lerp(self.speed, self.walk_speed, self.slide_deceleration_rate * time.dt * 2)
            if self.speed < self.walk_speed:
                self.speed = self.walk_speed
            move_amount = self.forward * self.speed * time.dt
        else:
            move_amount = (self.forward * move_direction.z + self.right * move_direction.x) * self.speed * time.dt

        if move_amount.length() > 0:
            hit_info = raycast(self.world_position, move_amount.normalized(), distance=move_amount.length() + 0.1, ignore=[self, self.gun, self.camera])
            if hit_info.hit and hit_info.entity != self.ground_entity:
                move_amount = move_amount.normalized() * max(0, hit_info.distance - 0.1)
                if self.is_sliding:
                    self.stop_slide()

        self.position += move_amount

        ground_check = raycast(self.world_position, self.down, distance=self.height * 0.5 + 0.1, ignore=[self, self.gun, self.camera])
        if ground_check.hit and self.velocity_y <= 0:
            if not self.grounded:
                self.grounded = True
                self.coyote_timer = self.coyote_time
            self.velocity_y = 0
            self.y = ground_check.point.y + (self.height * 0.5)
        else:
            if self.grounded:
                self.coyote_timer = self.coyote_time
            self.grounded = False
            self.velocity_y -= self.gravity_strength * time.dt
        self.y += self.velocity_y * time.dt

        if self.jump_buffer > 0 and self.coyote_timer > 0 and not self.is_sliding:
            self.velocity_y = self.jump_force
            self.grounded = False
            self.jump_buffer = 0
            self.coyote_timer = 0

        if held_keys['left mouse'] and not self.is_reloading and not self.is_sliding:
            if self.current_ammo > 0:
                self.shoot()
            else:
                self.start_reload()

        move_input = abs(move_direction.x) + abs(move_direction.z)
        if self.grounded and move_input > 0 and not self.is_sliding and not self.is_aiming:
            bob_speed = 6
            bob_amount_y = sin(time.time() * bob_speed) * 0.02
            bob_amount_x = sin(time.time() * bob_speed * 2) * 0.01
            self.camera_pivot.position = Vec3(bob_amount_x, self.height * 0.9 + bob_amount_y, 0)
        else:
            self.camera_pivot.position = Vec3(0, self.height * 0.9, 0)

        if self.grounded and move_input > 0 and not self.is_sliding and not self.is_aiming:
            self.gun.position = self.original_gun_position + Vec3(sin(time.time() * bob_speed) * 0.02, cos(time.time() * bob_speed / 2) * 0.02, 0)
        elif not self.is_aiming:
            self.gun.position = lerp(self.gun.position, self.original_gun_position, time.dt * 10)

    def input(self, key):
        if self.game_over:
            return

        if key == self.remap['space']:
            self.jump_buffer = self.jump_buffer_time

        if key == self.remap['crouch']:
            if self.grounded and not self.is_sliding:
                if held_keys[self.remap['sprint']]:
                    input_vector = Vec3(held_keys[self.remap['d']] - held_keys[self.remap['q']],
                                        0,
                                        held_keys[self.remap['z']] - held_keys[self.remap['s']]).normalized()
                    if self.forward.dot(input_vector) > 0.5:
                        self.start_slide()
                    else:
                        self.toggle_crouch()
                else:
                    self.toggle_crouch()
            elif self.is_crouching:
                self.toggle_crouch()

        if key == self.remap['crouch'] + ':up':
            if self.is_crouching and not self.is_sliding:
                self.toggle_crouch()
            elif self.is_sliding:
                self.stop_slide()

        if key == self.remap['reload']:
            self.start_reload()

        if key == 'right mouse down':
            self.toggle_aim(True)

        if key == 'right mouse up':
            self.toggle_aim(False)


    def toggle_aim(self, should_aim):
        if self.is_reloading or self.game_over:
            return
        self.is_aiming = should_aim
        if self.is_aiming:
            self.gun.animate_position(self.ads_position, duration=0.1)
            self.camera.animate('fov', self.ads_fov, duration=0.1)
            self.crosshair.disable()
        else:
            self.gun.animate_position(self.original_gun_position, duration=0.1)
            self.camera.animate('fov', self.normal_fov, duration=0.1)
            self.crosshair.enable()

    def start_reload(self):
        if self.game_over:
            return
        if not self.is_reloading and self.current_ammo < self.max_ammo:
            self.is_reloading = True
            self.reload_sound.play()
            self.gun.animate_rotation_z(self.original_gun_rotation.z - 30, duration=0.2)
            if self.is_aiming:
                self.toggle_aim(False)
            invoke(self.finish_reload, delay=self.reload_duration)

    def finish_reload(self):
        self.is_reloading = False
        self.current_ammo = self.max_ammo
        self.ammo_text.text = f"{self.current_ammo} / {self.max_ammo}"
        self.gun.animate_rotation_z(self.original_gun_rotation.z, duration=0.2)

    def shoot(self):
        if self.game_over:
            return
        if time.time() - self.last_shot < self.shoot_cooldown:
            return
        self.last_shot = time.time()
        self.current_ammo -= 1
        self.ammo_text.text = f"{self.current_ammo} / {self.max_ammo}"
        self.shot_sound.play()

        recoil_start_pos = self.gun.position
        self.gun.position -= self.gun.back * 0.1
        self.gun.rotation_x -= 5
        invoke(lambda: setattr(self.gun, 'position', recoil_start_pos), delay=0.05)
        invoke(lambda: setattr(self.gun, 'rotation_x', self.original_gun_rotation.x), delay=0.05)

        muzzle_flash = Entity(
            parent=self.gun,
            model='quad',
            texture='assets/textures/muzzle_flash.png',
            scale=0.4,
            position=(0, 0, 1),
            rotation_x=-90,
            color=color.white,
            billboard=True
        )
        destroy(muzzle_flash, delay=0.05)

        spread = 0.01 if self.is_aiming else 0.03
        hit_info = raycast(
            self.camera.world_position,
            self.camera.forward + Vec3(random.uniform(-spread, spread), random.uniform(-spread, spread), 0),
            distance=200,
            ignore=[self, self.gun, self.camera]
        )

        tracer = Entity(
            model=Mesh(
                vertices=[self.gun.world_position, hit_info.point if hit_info.hit else self.gun.world_position + self.camera.forward * 200],
                mode='line',
                thickness=2
            ),
            color=color.yellow
        )
        destroy(tracer, delay=0.03)

        if hit_info.hit:
            self.create_impact(hit_info)
            if "Enemy" in str(type(hit_info.entity)):
                hit_info.entity.take_damage(25)
            elif "Player" in str(type(hit_info.entity)):
                hit_player = hit_info.entity
                hit_player.take_damage(10)
                if self.on_player_hit:
                    self.on_player_hit(self, hit_player)

    def create_impact(self, hit_info):
        self.impact_sound.play()
        if "Enemy" in str(type(hit_info.entity)):
            particle_color = color.red
        else:
            particle_color = color.gray
            decal = Entity(
                parent=hit_info.entity,
                model='quad',
                texture='assets/textures/bullet_hole.png',
                position=hit_info.point + hit_info.normal * 0.01,
                rotation=Vec3(0, 0, random.uniform(0, 360)),
                look_at=-hit_info.normal,
                scale=0.1,
                double_sided=True,
                render_queue=1
            )
            destroy(decal, delay=15)

        for _ in range(5):
            p = Entity(model='quad', color=particle_color, scale=random.uniform(0.03, 0.08), position=hit_info.point, billboard=True)
            p.animate_position(p.position + Vec3(random.uniform(-.2, .2), random.uniform(-.2, .2), random.uniform(-.2, .2)), duration=.3)
            p.animate_scale(0, duration=.3)
            destroy(p, delay=0.31)

    def take_damage(self, amount):
        self.health = max(0, self.health - amount)
        damage_overlay = Entity(parent=self.camera.ui, model='quad', scale=100, color=color.rgba(255, 0, 0, 100))
        damage_overlay.fade_out(duration=0.2)

    def toggle_crouch(self):
        if not self.is_sliding:
            self.is_crouching = not self.is_crouching
            target_height = self.crouch_height if self.is_crouching else self.normal_height
            self.animate_height(target_height, duration=0.1)
            self.camera_pivot.animate_y(target_height * 0.9, duration=0.1)
            self.speed = self.walk_speed

    def start_slide(self):
        if self.grounded and not self.is_sliding:
            self.is_sliding = True
            self.is_crouching = True
            self.animate_height(self.crouch_height, duration=0.1)
            self.camera_pivot.animate_y(self.crouch_height * 0.9, duration=0.1)
            self.speed = self.slide_speed_boost
            self.stop_slide_task = invoke(self.stop_slide, delay=self.slide_duration)

    def stop_slide(self):
        if self.is_sliding:
            self.is_sliding = False
            if held_keys[self.remap['crouch']]:
                self.is_crouching = True
            else:
                self.is_crouching = False

            target_height = self.normal_height if not self.is_crouching else self.crouch_height
            self.animate_height(target_height, duration=0.1)
            self.camera_pivot.animate_y(target_height * 0.9, duration=0.1)
            self.speed = self.walk_speed
            if self.stop_slide_task:
                self.stop_slide_task.kill()

    def animate_height(self, target, duration):
        self.animate_scale_y(target, duration)
        self.height = target
