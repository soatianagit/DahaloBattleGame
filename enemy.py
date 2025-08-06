from ursina import *
import math
import time
import random


class Enemy(Entity):
    def __init__(self, position, player_to_chase, speed=2.5, health=100, attack_damage=5, is_boss=False, **kwargs):
        super().__init__(
            model='assets/models/enemy.glb',
            position=position,
            scale=1.5,
            collider='box',
            texture='white_cube',
            **kwargs
        )

        self.player_to_chase = player_to_chase
        self.speed = speed
        self.health = health
        self.attack_damage = attack_damage
        self.is_boss = is_boss

        self.walking = False
        self.animation_speed = 1.0
        if hasattr(self, 'animation'):
            self.animation.play('idle')

        self.last_attack = 0
        self.attack_cooldown = 2.0
        self.shooting_range = 25

        self.shoot_sound = Audio('assets/sounds/enemy_shoot.wav', autoplay=False)
        self.death_sound = Audio('assets/sounds/enemy_death.wav', autoplay=False)
        self.hit_sound = Audio('assets/sounds/enemy_hit.wav', autoplay=False)

    def update(self):
        if not self.player_to_chase or not self.player_to_chase.enabled:
            return

        direction = self.player_to_chase.position - self.position
        dist = distance_xz(self, self.player_to_chase)

        self.look_at_2d(self.player_to_chase.position, 'y')

        if dist > 2.5:
            if not self.walking:
                self.walking = True
                if hasattr(self, 'animation'):
                    self.animation.play('walk')

            move_dir = direction.normalized()

            # Raycast droit devant
            forward_hit = raycast(
                self.world_position + Vec3(0, 0.5, 0),
                move_dir,
                distance=1,
                ignore=[self]
            )

            if not forward_hit.hit:
                self.position += move_dir * self.speed * time.dt
            else:
                # Obstacle détecté devant : essaie de contourner (gauche ou droite)
                right = Vec3(move_dir.z, 0, -move_dir.x)  # Perpendiculaire droite
                left = Vec3(-move_dir.z, 0, move_dir.x)   # Perpendiculaire gauche

                right_pos = self.position + right * 0.6
                left_pos = self.position + left * 0.6

                right_clear = not raycast(self.position + Vec3(0, 0.5, 0), right, distance=0.6, ignore=[self]).hit
                left_clear = not raycast(self.position + Vec3(0, 0.5, 0), left, distance=0.6, ignore=[self]).hit

                # Priorité à la droite, sinon gauche
                if right_clear:
                    self.position += right.normalized() * self.speed * 0.7 * time.dt
                elif left_clear:
                    self.position += left.normalized() * self.speed * 0.7 * time.dt
                else:
                    # Bloqué à droite et à gauche : ne bouge pas
                    pass
        else:
            if self.walking:
                self.walking = False
                if hasattr(self, 'animation'):
                    self.animation.play('idle')

        # Attaque
        if dist <= self.shooting_range and time.time() - self.last_attack > self.attack_cooldown:
            self.attack()
            self.last_attack = time.time()


    def look_at_2d(self, target, axis):
        direction = target - self.position
        if axis == 'y':
            self.rotation_y = math.degrees(math.atan2(direction.x, direction.z)) + 180

    def attack(self):
        if hasattr(self, 'animation'):
            self.animation.play('attack')
            invoke(self.resume_idle_animation, delay=self.attack_cooldown * 0.5)

        self.shoot_sound.play()

        direction = (self.player_to_chase.position - self.position).normalized()
        direction += Vec3(random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), 0)

        hit_info = raycast(
            self.world_position + Vec3(0, 1, 0),
            direction,
            distance=self.shooting_range,
            ignore=[self]
        )

        if hit_info.hit:
            tracer = Entity(
                model=Mesh(vertices=[self.world_position + Vec3(0, 1, 0), hit_info.point], mode='line', thickness=1),
                color=color.red
            )
            if hit_info.entity == self.player_to_chase and hasattr(hit_info.entity, 'take_damage'):
                hit_info.entity.take_damage(self.attack_damage)
        else:
            tracer = Entity(
                model=Mesh(
                    vertices=[self.world_position + Vec3(0, 1, 0), self.position + direction * 10],
                    mode='line',
                    thickness=1
                ),
                color=color.red
            )

        destroy(tracer, delay=0.1)

    def resume_idle_animation(self):
        if hasattr(self, 'animation'):
            self.animation.play('idle')

    def take_damage(self, amount):
        self.health -= amount
        self.hit_sound.play()
        self.blink(color.red, duration=0.2)

        if self.health <= 0:
            self.die()

    def die(self):
        if hasattr(self, 'on_death_callback') and self.on_death_callback:
            self.on_death_callback(self)

        if hasattr(self, 'animation'):
            self.animation.play('die')

        self.collider = None
        self.death_sound.play()
        destroy(self, delay=2 if hasattr(self, 'animation') else 0.5)


def distance_xz(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.z - b.z) ** 2)
